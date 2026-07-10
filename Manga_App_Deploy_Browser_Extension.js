// Chrome Extension - manifest.json
{
  "manifest_version": 3,
  "name": "MangaTracker",
  "version": "1.0",
  "permissions": ["storage", "activeTab"],
  "action": {
    "default_popup": "popup.html"
  },
  "content_scripts": [{
    "matches": ["<all_urls>"],
    "js": ["content.js"]
  }]
}

// content.js - Track manga reading automatically
chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  if (request.type === 'track_manga') {
    const url = window.location.href;
    const title = document.title;
    
    // Extract manga info from current page
    const mangaData = {
      url: url,
      title: title,
      chapter: extractChapter(url, title),
      timestamp: Date.now()
    };
    
    // Save to local storage
    chrome.storage.local.get(['manga_history'], (result) => {
      const history = result.manga_history || [];
      history.push(mangaData);
      chrome.storage.local.set({ manga_history: history });
    });
  }
});