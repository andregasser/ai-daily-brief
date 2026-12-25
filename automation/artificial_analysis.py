"""Discover first-party benchmark reports from the public, dated changelog."""
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
import re
from urllib.parse import urlsplit

NAME = "Artificial Analysis"
HOST = "artificialanalysis.ai"
DOMAIN = "https://" + HOST
RESERVED = 2


class Changelog(HTMLParser):
    """Read date groups and linked cards only. Ignore navigation and provider lists."""

    def __init__(self):
        super().__init__()
        self.day = self.link = self.field = None
        self.cards = []

    def handle_starttag(self, tag, attrs):
        if tag == "h4":
            self.day = self.link = None
            self.field = tag
            self.parts = []
        elif tag == "a" and self.day:
            self.link = re.fullmatch(r"(?:https://artificialanalysis\.ai)?/((articles|models)/[a-zA-Z0-9][\w.-]*)/?",
                                     dict(attrs).get("href") or "", re.ASCII)
            self.title = self.summary = ""
        elif self.link and tag in {"h3", "p"}:
            self.field = tag
            self.parts = []

    def handle_data(self, data):
        if self.field:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == self.field:
            text = " ".join("".join(self.parts).split())
            self.field = None
            if tag == "h4":
                try:
                    self.day = datetime.strptime(text, "%d %b %Y").date()
                except ValueError:
                    self.day = None
            elif tag == "h3":
                self.title = text[:260]
            elif tag == "p":
                self.summary = text[:300]
        elif tag == "a" and self.link:
            if self.title:
                url = DOMAIN + "/" + self.link[1]
                self.cards.append((self.day, self.link[2], url, self.title, self.summary))
            self.link = self.field = None


def entries(payload, source, cutoff, *, today=None):
    parser = Changelog()
    parser.feed(payload.decode("utf-8", errors="replace"))
    parser.close()
    if not parser.cards:
        raise ValueError("No dated Artificial Analysis cards found")
    today = today or datetime.now(timezone.utc).date()
    start = cutoff.astimezone(timezone.utc).date()
    items, models, seen = [], [], set()
    # One live page can have several effort levels. Never combine their numbers.
    for day, kind, url, title, summary in sorted(parser.cards, key=lambda card: card[0], reverse=True):
        if day > today or url in seen:
            continue
        seen.add(url)
        model = kind == "models"
        if model and day >= today - timedelta(days=14):
            models.append({"url": url, "model": title.split(" (")[0], "source": NAME,
                           "role": source["role"], "listed_on": day.isoformat()})
        # Only a calendar day is known. Recheck the boundary day for late additions.
        if day >= start:
            items.append(dict(source=NAME, source_url=source["feed"], role=source["role"],
                              roles=source["roles"], tier=source["tier"], url=url, title=title,
                              summary=summary, published_at=day.isoformat(),
                              benchmark_kind="model" if model else "article"))
    return items[:40], models


def comparison_pages(candidates, models):
    """Relevant, previously listed models may be context, never fresh events by default."""
    matches = []
    for item in candidates:
        if item.get("source") == NAME:
            continue
        for page in models:
            name = page["model"]
            if len(name) < 5 or not any(c.isdigit() for c in name):
                continue
            # A family name is insufficient evidence for a distinct variant.
            suffix = r"(?![\w-]|\.\d|\s+(?:mini|pro|flash|nano|lite|turbo|max|preview|plus|instruct|ultra)\b)"
            if re.search(r"(?<!\w)" + re.escape(name) + suffix, item["title"], re.I):
                if page not in matches:
                    matches.append(page)
                if len(matches) == RESERVED:
                    return matches
    return matches


def picks(items):
    """Prefer one fresh article and one model when both are available."""
    fresh = [c for c in items if c.get("benchmark_kind") and not c.get("low_priority")]
    fresh.sort(key=lambda c: c["published_at"], reverse=True)
    articles = [c for c in fresh if c["benchmark_kind"] == "article"]
    models = [c for c in fresh if c["benchmark_kind"] == "model"]
    return articles[:1] + models[:1] if articles and models else fresh[:RESERVED]


def is_report(url):
    parsed = urlsplit(url)
    return parsed.hostname == HOST and parsed.path.startswith(("/articles/", "/models/"))


def validate_story(story):
    """Named benchmarks need direct evidence in the reader-facing source list."""
    sources = [urlsplit(s["url"]) for s in story["sources"]]
    paths = {s.path.rstrip("/") for s in sources if s.hostname == HOST and s.scheme == "https"}
    if paths.intersection({"", "/changelog", "/articles", "/models"}):
        raise ValueError("Cite a direct Artificial Analysis report instead of its discovery page")
    if not paths:
        for lang in ("de", "en"):
            for text in [story["title"][lang], *story["body"][lang]]:
                if NAME.casefold() in " ".join(text.casefold().split()):
                    raise ValueError("Link the Artificial Analysis measurement cited in the story")
