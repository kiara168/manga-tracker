-- PostgreSQL Schema
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(100),
    email VARCHAR(255),
    preferred_language VARCHAR(10) DEFAULT 'en',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE manga (
    id SERIAL PRIMARY KEY,
    title VARCHAR(255),
    alt_titles TEXT[],
    mal_id INT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE manga_sites (
    id SERIAL PRIMARY KEY,
    manga_id INT REFERENCES manga(id),
    site_name VARCHAR(100),
    site_url VARCHAR(500),
    manga_url VARCHAR(500),
    last_chapter VARCHAR(50),
    last_updated TIMESTAMP,
    language VARCHAR(10),
    available BOOLEAN DEFAULT TRUE
);

CREATE TABLE reading_history (
    id SERIAL PRIMARY KEY,
    user_id INT REFERENCES users(id),
    manga_id INT REFERENCES manga(id),
    chapter VARCHAR(50),
    read_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    source VARCHAR(50), -- 'History', 'Bookmarks', 'Manual'
    site_url VARCHAR(500)
);