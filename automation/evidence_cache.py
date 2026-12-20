"""Shared by the daily runner's sequential retrieval batches, never by worker threads."""
from contextlib import contextmanager
from datetime import date
import json
import os
import sqlite3
import time
from urllib.parse import urlsplit

FAILURE_WINDOW = 6 * 3600
COOLDOWN = 30 * 60


def host(url):
    try:
        return urlsplit(url).hostname or ""
    except ValueError:
        return ""


class EvidenceCache:
    def __init__(self, db):
        self.db = db
        self.day = date.today().isoformat()  # runner exports TZ before starting Python
        self.now = time.time()
        db.executescript("""
            CREATE TABLE IF NOT EXISTS pages(url TEXT PRIMARY KEY, day TEXT, result TEXT);
            CREATE TABLE IF NOT EXISTS failures(host TEXT, url TEXT, error TEXT, at REAL);
        """)
        db.execute("DELETE FROM pages WHERE day != ?", (self.day,))
        db.execute("DELETE FROM failures WHERE at <= ?", (self.now - FAILURE_WINDOW,))
        db.commit()

    def warnings(self):
        rows = self.db.execute("""
            SELECT host, count(*), max(at) FROM failures WHERE host != ''
            GROUP BY host HAVING count(*) >= 2 OR max(error = 'HTTP 429')
            ORDER BY max(at) DESC LIMIT 30
        """)
        return {domain: count for domain, count, _ in rows}

    def lookup(self, item):
        url = item["url"]
        source = item.get("source", item.get("name", ""))
        row = self.db.execute("SELECT result FROM pages WHERE url=? AND day=?", (url, self.day)).fetchone()
        if row:
            return dict(json.loads(row[0]), source=source, cached=True, elapsed_seconds=0)
        # A forbidden page does not imply that every article on its host is inaccessible.
        recent = self.db.execute("""
            SELECT error FROM failures WHERE at > ? AND
                ((url=? AND error='HTTP 403') OR (host=? AND error='HTTP 429'))
            ORDER BY at DESC LIMIT 1
        """, (self.now - COOLDOWN, url, host(url))).fetchone()
        if recent:
            return dict(url=url, source=source, status="error", error=recent[0],
                        cooldown=True, elapsed_seconds=0)
        return None

    def record(self, page):
        url = page["url"]
        with self.db:
            if page["status"] == "ok":
                self.db.execute("INSERT OR REPLACE INTO pages VALUES (?, ?, ?)",
                                (url, self.day, json.dumps(page, ensure_ascii=False)))
                self.db.execute("DELETE FROM failures WHERE url=?", (url,))
            else:
                self.db.execute("INSERT INTO failures VALUES (?, ?, ?, ?)",
                                (host(url), url, page.get("error", "unknown"), time.time()))


@contextmanager
def open_cache():
    path = os.environ.get("BRIEF_EVIDENCE_CACHE")
    if not path:
        yield None
        return
    db = None
    try:
        try:
            db = sqlite3.connect(path)
            cache = EvidenceCache(db)
        except sqlite3.Error as exc:
            print(f"Evidence cache unavailable ({type(exc).__name__}); fetching directly", flush=True)
            cache = None
        yield cache
    finally:
        if db is not None:
            db.close()


def retrieval_warnings():
    with open_cache() as cache:
        return cache.warnings() if cache else {}
