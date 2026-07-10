import json
import re
import csv
from datetime import datetime
from collections import defaultdict
from typing import List, Optional
import os
import asyncio

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import aiohttp
from bs4 import BeautifulSoup

app = FastAPI(title="MangaTracker API", version="2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# =============================================
# PYDANTIC MODELS
# =============================================

class MangaEntry(BaseModel):
    title: str
    last_chapter: str
    last_read_date: str
    first_read_date: str
    chapters_read: int
    total_visits: int
    domain: str
    url: str

class MangaSite(BaseModel):
    site_name: str
    site_url: str
    manga_url: str
    chapter_url: Optional[str]
    language: str
    available: bool

# =============================================
# CONSTANTS & HELPERS (unchanged from previous)
# =============================================

MANGA_DOMAINS = [
    'mangadex.org', 'bato.to', 'bato.si', 'manganelo.com', 'manganato.com',
    'mangapark.net', 'mangakatana.com', 'mangabuddy.com', 'mangahere.co',
    'mangareader.net', 'kenmei.co', 'mangasushi.org', 'alpha-manga.com',
    'gdscans.com', 'kunmanga.com', 'en-thunderscans.com', 'violetscans.org',
    'lhtranslation.net', 'mangaplus.shueisha.co.jp'
]

MANGA_KEYWORDS = [
    'manga', 'manhwa', 'manhua', 'webtoon', 'chapter', 'ch.', 'ch-', 'ch_',
    'episode', 'isekai', 'tensei', 'reincarnation', 'villainess',
    'shoujo', 'shonen', 'fantasy', 'romance', 'comedy'
]

def parse_timestamp(value):
    if not value:
        return None
    try:
        val = float(value)
    except:
        return None
    if val > 1e15:
        return datetime.fromtimestamp(val / 1_000_000)
    elif val > 1e12:
        return datetime.fromtimestamp(val / 1_000)
    else:
        return datetime.fromtimestamp(val)

def is_valid_manga_name(name):
    if not name or not isinstance(name, str):
        return False
    name = name.strip()
    invalid = ['Loading...', 'AkiyaMart', 'Google Search', 'Zocdoc',
               'Tracker | Veho', 'No longer available', 'Teach Me First!',
               'Sign in', 'Login', 'Account', 'Booking', 'discover.com',
               'MangaDex', 'Bato.to', 'Kenmei', 'Alpha Manga', 'GD Scans']
    if any(p.lower() in name.lower() for p in invalid):
        return False
    if re.match(r'^\d+$', name):
        return False
    if re.match(r'^[-\s\d|]*$', name):
        return False
    if len(name) < 2:
        return False
    return True

def extract_manga_name(title, url=""):
    if not title:
        return None
    name = title
    patterns = [
        r' - Chapter \d+.*', r' \| .*', r' - Read Free Manga Online.*',
        r' - MangaDex.*', r' - GD Scans.*', r' Chapter \d+.*',
        r' - Volume.*', r' - Side Story.*', r' - Google Search.*',
        r' - Bato.to.*', r' \[.*\]', r' \(.*\)',
        r'^2 \| ', r'^3 \| ', r'^4 \| ', r'^5 \| ', r'^6 \| ', r'^7 \| ',
        r'^8 \| ', r'^9 \| ', r'^10 \| ', r'^11 \| ', r'^12 \| ',
        r'^13 \| ', r'^14 \| ', r'^15 \| ', r'^16 \| ', r'^17 \| ',
        r'^18 \| ', r'^19 \| ', r'^20 \| ', r'^21 \| ', r'^22 \| ',
        r'^23 \| ', r'^24 \| ', r'^25 \| ', r'^26 \| ', r'^27 \| ',
        r'^28 \| ', r'^29 \| ', r'^30 \| '
    ]
    for pattern in patterns:
        name = re.sub(pattern, '', name)
    name = re.sub(r'\s+', ' ', name).strip()
    if not is_valid_manga_name(name) and url:
        if 'mangadex.org/title/' in url:
            match = re.search(r'title/[^/]+/([^/?]+)', url)
            if match:
                extracted = match.group(1).replace('-', ' ').title()
                if is_valid_manga_name(extracted):
                    return extracted
        elif 'bato.si/title/' in url:
            match = re.search(r'title/\d+-en-(.+?)/', url)
            if match:
                extracted = match.group(1).replace('-', ' ').replace('_', ' ').title()
                if is_valid_manga_name(extracted):
                    return extracted
        # fallback: try to extract from URL path
        match = re.search(r'(?:manga|comic|series)/([^/?]+)', url)
        if match:
            extracted = match.group(1).replace('-', ' ').title()
            if is_valid_manga_name(extracted):
                return extracted
    return name if is_valid_manga_name(name) else None

def extract_chapter(url, title):
    patterns = [
        r'chapter[_-](\d+(?:\.\d+)?)',
        r'ch[_-](\d+(?:\.\d+)?)',
        r'Chapter (\d+(?:\.\d+)?)',
        r'ch\.(\d+(?:\.\d+)?)',
        r'/chapter/(\d+(?:\.\d+)?)',
        r'ch_(\d+)', r'-ch-(\d+)', r'chapter/(\d+)', r'ch(\d+)',
        r'episode[_-](\d+)', r'ep[_-](\d+)', r'Ep\.? (\d+)', r'#(\d+)'
    ]
    for pattern in patterns:
        match = re.search(pattern, url.lower())
        if match:
            return match.group(1)
    for pattern in patterns:
        match = re.search(pattern, title.lower())
        if match:
            return match.group(1)
    return "Bookmarked"

def get_domain_from_url(url):
    try:
        if '://' in url:
            domain = url.split('://')[1].split('/')[0]
            if domain.startswith('www.'):
                domain = domain[4:]
            return domain
    except:
        pass
    return "unknown"

def is_manga_url(url):
    url_lower = url.lower()
    for domain in MANGA_DOMAINS:
        if domain in url_lower:
            return True
    if 'chapter' in url_lower and any(k in url_lower for k in ['manga', 'mangadex', 'bato', 'comic']):
        return True
    return False

# =============================================
# PARSER FUNCTIONS (unchanged)
# =============================================

def parse_history_file(file_content: bytes):
    try:
        data = json.loads(file_content)
    except Exception as e:
        raise ValueError(f"Invalid JSON: {e}")

    entries = None
    if isinstance(data, list):
        entries = data
    elif isinstance(data, dict):
        for key in ['history', 'visits', 'items', 'entries', 'places']:
            if key in data and isinstance(data[key], list):
                entries = data[key]
                break
        if entries is None:
            entries = [data]

    manga_dict = defaultdict(lambda: {
        'last_chapter': '',
        'last_date': datetime.min,
        'chapters_read': set(),
        'total_visits': 0,
        'first_date': datetime.max,
        'urls': set(),
        'domain': ''
    })

    for entry in entries:
        if not isinstance(entry, dict):
            continue
        url = entry.get('url') or entry.get('href') or entry.get('uri')
        if not url:
            continue
        url = str(url)

        title = entry.get('title') or entry.get('name') or entry.get('text')
        if title:
            title = str(title)

        ts = None
        for field in ['time_usec', 'visitTime', 'lastVisitTime', 'time', 'timestamp']:
            if field in entry and entry[field]:
                ts = parse_timestamp(entry[field])
                if ts:
                    break

        visits = entry.get('visitCount') or entry.get('visit_count')
        if visits is None:
            visits = 0
        try:
            visits = int(visits)
        except:
            visits = 0

        if not is_manga_url(url):
            continue

        manga_name = extract_manga_name(title, url)
        if not manga_name:
            continue

        chapter = extract_chapter(url, title or '')
        domain = get_domain_from_url(url)

        current = manga_dict[manga_name]
        if ts:
            if ts > current['last_date']:
                current['last_date'] = ts
                current['last_chapter'] = chapter
            if ts < current['first_date']:
                current['first_date'] = ts
        current['chapters_read'].add(chapter)
        current['total_visits'] += visits
        current['urls'].add(url)
        current['domain'] = domain

    result = []
    for manga_name, data in manga_dict.items():
        result.append({
            'title': manga_name,
            'last_chapter': data['last_chapter'],
            'last_read_date': data['last_date'].strftime('%Y-%m-%d') if data['last_date'] > datetime.min else 'Never',
            'first_read_date': data['first_date'].strftime('%Y-%m-%d') if data['first_date'] > datetime.min else 'Never',
            'chapters_read': len(data['chapters_read']),
            'total_visits': data['total_visits'],
            'domain': data['domain'],
            'url': list(data['urls'])[0] if data['urls'] else ''
        })
    return result

def parse_bookmarks_file(file_content: bytes):
    content = file_content.decode('utf-8', errors='ignore')
    link_pattern = r'<A\s+HREF="([^"]+)"[^>]*>([^<]+)</A>'
    matches = re.findall(link_pattern, content, re.IGNORECASE)

    manga_dict = defaultdict(lambda: {
        'bookmark_date': datetime.max,
        'urls': set(),
        'original_titles': set()
    })

    for url, title in matches:
        url = url.strip()
        title = title.strip()
        if not url:
            continue
        if not is_manga_url(url):
            continue
        manga_name = extract_manga_name(title, url)
        if not manga_name:
            continue
        current = manga_dict[manga_name]
        current['urls'].add(url)
        current['original_titles'].add(title)

    result = []
    for manga_name, data in manga_dict.items():
        result.append({
            'title': manga_name,
            'url': list(data['urls'])[0] if data['urls'] else '',
            'original_title': list(data['original_titles'])[0] if data['original_titles'] else '',
            'bookmark_date': 'Unknown'
        })
    return result

# =============================================
# ENHANCED SITE SEARCHER
# =============================================

class SiteSearcher:
    def __init__(self):
        self.timeout = 10  # seconds
        self.session = None

    async def _get_session(self):
        if self.session is None:
            self.session = aiohttp.ClientSession()
        return self.session

    async def _fetch_html(self, url, params=None):
        try:
            session = await self._get_session()
            async with session.get(url, params=params, timeout=self.timeout, headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }) as resp:
                if resp.status == 200:
                    return await resp.text()
                return None
        except:
            return None

    # ---------- MangaDex (API) ----------
    async def search_mangadex(self, title: str, language: str = 'en') -> List[dict]:
        session = await self._get_session()
        params = {
            'title': title,
            'translatedLanguage[]': [language],
            'limit': 5
        }
        try:
            async with session.get('https://api.mangadex.org/manga', params=params, timeout=self.timeout) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    results = []
                    for item in data.get('data', []):
                        manga_id = item['id']
                        attrs = item['attributes']
                        title_data = attrs.get('title', {})
                        # get latest chapter
                        chapter_params = {
                            'manga': manga_id,
                            'translatedLanguage[]': [language],
                            'limit': 1,
                            'order[chapter]': 'desc'
                        }
                        async with session.get('https://api.mangadex.org/chapter', params=chapter_params, timeout=self.timeout) as ch_resp:
                            ch_data = await ch_resp.json()
                            latest_chapter = 'Unknown'
                            chapter_url = ''
                            if ch_data.get('data'):
                                chapter_data = ch_data['data'][0]
                                latest_chapter = chapter_data['attributes'].get('chapter', 'Unknown')
                                chapter_url = f"https://mangadex.org/chapter/{chapter_data['id']}"
                        results.append({
                            'title': title_data.get(language, title_data.get('en', title_data.get('ja', 'Unknown'))),
                            'manga_id': manga_id,
                            'latest_chapter': latest_chapter,
                            'chapter_url': chapter_url,
                            'site': 'MangaDex',
                            'manga_url': f"https://mangadex.org/title/{manga_id}"
                        })
                    return results
        except:
            pass
        return []

    # ---------- Bato.to ----------
    async def search_bato(self, title: str) -> Optional[dict]:
        html = await self._fetch_html('https://bato.to/search', params={'word': title})
        if not html:
            return None
        soup = BeautifulSoup(html, 'html.parser')
        # Look for the first search result link
        result = soup.find('a', href=re.compile(r'/title/\d+'))
        if result:
            href = result.get('href')
            manga_url = f"https://bato.to{href}" if href.startswith('/') else href
            manga_title = result.text.strip()
            return {
                'site': 'Bato.to',
                'manga_url': manga_url,
                'title': manga_title,
                'latest_chapter': 'Unknown'  # we could fetch later, but for now just the manga page
            }
        return None

    # ---------- MangaNato ----------
    async def search_manganato(self, title: str) -> Optional[dict]:
        html = await self._fetch_html('https://manganato.com/search/story', params={'q': title})
        if not html:
            return None
        soup = BeautifulSoup(html, 'html.parser')
        # First result is usually a div with class 'search-story-item'
        result = soup.find('a', href=re.compile(r'/manga/[a-zA-Z0-9-]+'), class_='item-title')
        if result:
            href = result.get('href')
            manga_url = href if href.startswith('http') else f"https://manganato.com{href}"
            manga_title = result.text.strip()
            return {
                'site': 'MangaNato',
                'manga_url': manga_url,
                'title': manga_title,
                'latest_chapter': 'Unknown'
            }
        return None

    # ---------- MangaKatana ----------
    async def search_mangakatana(self, title: str) -> Optional[dict]:
        html = await self._fetch_html('https://mangakatana.com/search', params={'q': title})
        if not html:
            return None
        soup = BeautifulSoup(html, 'html.parser')
        result = soup.find('a', href=re.compile(r'/manga/'))
        if result:
            href = result.get('href')
            manga_url = f"https://mangakatana.com{href}" if href.startswith('/') else href
            manga_title = result.text.strip()
            return {
                'site': 'MangaKatana',
                'manga_url': manga_url,
                'title': manga_title,
                'latest_chapter': 'Unknown'
            }
        return None

    # ---------- Main public method ----------
    async def find_sites_for_manga(self, title: str, language: str = 'en') -> List[MangaSite]:
        sites = []

        # 1. MangaDex (API)
        mangadex_results = await self.search_mangadex(title, language)
        for res in mangadex_results:
            sites.append(MangaSite(
                site_name='MangaDex',
                site_url='https://mangadex.org',
                manga_url=res['manga_url'],
                chapter_url=res.get('chapter_url'),
                language=language,
                available=True
            ))

        # 2. Bato.to
        bato = await self.search_bato(title)
        if bato:
            sites.append(MangaSite(
                site_name='Bato.to',
                site_url='https://bato.to',
                manga_url=bato['manga_url'],
                chapter_url=None,
                language='en',  # Bato has multiple languages, but we'll assume en for now
                available=True
            ))

        # 3. MangaNato
        manganato = await self.search_manganato(title)
        if manganato:
            sites.append(MangaSite(
                site_name='MangaNato',
                site_url='https://manganato.com',
                manga_url=manganato['manga_url'],
                chapter_url=None,
                language='en',
                available=True
            ))

        # 4. MangaKatana
        mangakatana = await self.search_mangakatana(title)
        if mangakatana:
            sites.append(MangaSite(
                site_name='MangaKatana',
                site_url='https://mangakatana.com',
                manga_url=mangakatana['manga_url'],
                chapter_url=None,
                language='en',
                available=True
            ))

        return sites

# Instantiate searcher
searcher = SiteSearcher()

# =============================================
# API ENDPOINTS
# =============================================

@app.post("/api/upload/history")
async def upload_history(file: UploadFile = File(...)):
    content = await file.read()
    try:
        entries = parse_history_file(content)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {
        'total_entries': len(entries),
        'unique_manga': len(entries),
        'manga_list': entries
    }

@app.post("/api/upload/bookmarks")
async def upload_bookmarks(file: UploadFile = File(...)):
    content = await file.read()
    try:
        entries = parse_bookmarks_file(content)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {
        'total_entries': len(entries),
        'manga_list': entries
    }

@app.post("/api/upload/both")
async def upload_both(
    history_file: UploadFile = File(...),
    bookmarks_file: UploadFile = File(...)
):
    history_content = await history_file.read()
    bookmarks_content = await bookmarks_file.read()
    try:
        history_entries = parse_history_file(history_content)
        bookmark_entries = parse_bookmarks_file(bookmarks_content)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    combined = {}
    for entry in history_entries:
        combined[entry['title']] = entry
    for entry in bookmark_entries:
        if entry['title'] not in combined:
            combined[entry['title']] = {
                'title': entry['title'],
                'last_chapter': 'Bookmarked',
                'last_read_date': 'Never',
                'first_read_date': 'Never',
                'chapters_read': 0,
                'total_visits': 0,
                'domain': get_domain_from_url(entry['url']),
                'url': entry['url']
            }
    return {
        'history_count': len(history_entries),
        'bookmark_count': len(bookmark_entries),
        'unique_manga': len(combined),
        'manga_list': list(combined.values())
    }

@app.get("/api/search")
async def search_manga(title: str, language: str = 'en'):
    sites = await searcher.find_sites_for_manga(title, language)
    return {
        'title': title,
        'sites': sites
    }

@app.get("/api/detect-language")
async def detect_language(accept_language: str = 'en-US'):
    lang = accept_language.split(',')[0].split('-')[0]
    return {'language': lang, 'display_language': accept_language}

# =============================================
# RUN
# =============================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)