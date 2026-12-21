"""Parallel, bounded public-page excerpts; fetched text is evidence, never code."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from html.parser import HTMLParser
import ipaddress
import re
import socket
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

try:
    from .evidence_cache import host, open_cache
except ImportError:
    from evidence_cache import host, open_cache

MAX_PAGE_BYTES = 3_000_000
MAX_PAGES = 24
EXCERPT_CHARS = 5000
PASSAGE_MARKERS = (
    r"attempted questions|denominator|sample size|confidence interval|Stichprobe|Konfidenzintervall|Nenner",
    r"limitations?\b|excluding|excluded|caveats?|eligibility|restrictions|Einschränkung|ausgeschlossen",
    r"methodology|methods\b|participants|respondents|Methodik|Methoden|Teilnehmende|Befragte",
    r"results\b|findings\b|pricing|availability|Ergebnisse|Verfügbarkeit|Preisgestaltung",
)


def article_excerpt(text: str) -> str:
    """Keep the lead and up to two later passages, in order, with explicit gaps."""
    if len(text) <= EXCERPT_CHARS:
        return text
    gap = " […] "
    width = 950
    starts = []
    for pattern in PASSAGE_MARKERS:
        for match in re.compile(pattern, re.IGNORECASE).finditer(text, 3100):
            start = min(len(text) - width, max(3100, match.start() - 440))
            if all(abs(start - old) >= width for old in starts):
                starts.append(start)
                break
        if len(starts) == 2:
            break
    if not starts:
        return text[:EXCERPT_CHARS]
    # Spend unused space on the introduction. Merge overlaps so a paragraph
    # is never repeated or presented as the continuation of an unrelated one.
    end = EXCERPT_CHARS - len(starts) * (width + len(gap))
    spans = [(0, end)]
    for start in sorted(starts):
        if start <= spans[-1][1]:
            spans[-1] = (spans[-1][0], max(spans[-1][1], start + width))
        else:
            spans.append((start, start + width))
    parts = []
    for start, end in spans:
        # Avoid cutting through a word or number where possible.
        if start:
            boundary = text.find(" ", start, start + 60)
            if boundary >= 0:
                start = boundary + 1
        if end < len(text):
            boundary = text.rfind(" ", end - 60, end)
            if boundary >= 0:
                end = boundary
        parts.append(text[start:end])
    return gap.join(parts)


def public_url(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"} or not parts.hostname or parts.username or parts.password:
        raise ValueError("Only public HTTP(S) sources are accepted")
    if parts.port not in {None, 80, 443}:
        raise ValueError("Nonstandard source port")
    addresses = socket.getaddrinfo(parts.hostname, parts.port or (443 if parts.scheme == "https" else 80), type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(item[4][0]).is_global for item in addresses):
        raise ValueError("Non-public source address")
    return url


class PublicRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        public_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class ArticleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip = 0
        self.parts = []
        self.main_parts = []
        self.main = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "nav", "footer", "noscript"}:
            self.skip += 1
        if tag in {"main", "article"}:
            self.main += 1

    def handle_endtag(self, tag):
        if tag in {"script", "style", "nav", "footer", "noscript"}:
            self.skip = max(0, self.skip - 1)
        if tag in {"main", "article"}:
            self.main = max(0, self.main - 1)

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.parts.append(data.strip())
            if self.main:
                self.main_parts.append(data.strip())

    def text(self):
        return re.sub(r"\s+", " ", " ".join(self.main_parts or self.parts)).strip()


def fetch_page(item: dict) -> dict:
    started = time.monotonic()
    result = {"url": item["url"], "source": item.get("source", item.get("name", "")), "status": "error"}
    try:
        request = Request(public_url(item["url"]), headers={"User-Agent": "AI-Daily-Brief/1.0", "Accept": "text/html,text/plain"})
        with build_opener(PublicRedirect()).open(request, timeout=10) as response:
            if response.headers.get_content_type() not in {"text/html", "text/plain", "application/xhtml+xml"}:
                raise ValueError("Non-text source; use targeted web verification")
            content = response.read(MAX_PAGE_BYTES + 1)
            if len(content) > MAX_PAGE_BYTES:
                raise ValueError("Source exceeds byte limit")
            parser = ArticleText()
            parser.feed(content.decode(response.headers.get_content_charset() or "utf-8", errors="replace"))
            text = parser.text()
            if len(text) < 150:
                raise ValueError("No useful source text")
            result.update(status="ok", fetched_at=datetime.now(timezone.utc).isoformat(),
                          final_url=response.url, text=article_excerpt(text), truncated=len(text) > EXCERPT_CHARS)
    except HTTPError as exc:
        result["error"] = f"HTTP {exc.code}"
        exc.close()
    except ValueError as exc:
        reason = str(exc)
        result["error"] = reason if reason in {
            "Source exceeds byte limit", "No useful source text",
            "Non-text source; use targeted web verification"
        } else "ValueError"
    except Exception as exc:
        result["error"] = type(exc).__name__  # No arbitrary response bodies in diagnostics.
    result["elapsed_seconds"] = round(time.monotonic() - started, 3)
    return result


def prefetch(candidates: list[dict], manual_checks: list[dict], checkpoint=None, *, references=()) -> list[dict]:
    # Mandatory checks retain their slots. Keep the collector's per-source rounds
    # while preferring accessible originals within each round. Retrieval order
    # never changes the candidate list presented to the research editor.
    references = list(references)
    with open_cache() as cache:
        warnings = cache.warnings() if cache else {}
        manual = [x for x in manual_checks if x.get("mandatory")]
        saved = {item["url"]: cache.lookup(item) for item in candidates + manual + references} if cache else {}
        rounds = {}
        ranked = []
        for item in candidates:
            source = item.get("source") or item["url"]
            hit = saved.get(item["url"])
            paused = bool(hit and hit.get("cooldown"))
            unreliable = hit is None and host(item["url"]) in warnings
            # A paused article must not displace an accessible one from the same publisher.
            group = (source, paused, unreliable)
            rank = rounds.get(group, 0)
            rounds[group] = rank + 1
            ranked.append(((paused, unreliable, rank, item.get("role") != "primary"), item))
        ranked.sort(key=lambda pair: pair[0])
        # Reserve up to a quarter of feed slots for different independent
        # publishers. Unused slots return to the normal ranking.
        available = MAX_PAGES - len({item["url"] for item in manual})
        reserved = []
        used_hosts = {host(item["url"]) for item in manual}
        for role in ("journalism", "contrarian", "journalism")[:max(0, available // 4)]:
            for (paused, unreliable, _, _), item in ranked:
                domain = host(item["url"])
                if (not paused and not unreliable and domain not in used_hosts
                        and role in (item.get("roles") or [item.get("role")])):
                    reserved.append(item)
                    used_hosts.add(domain)
                    break
        selected, urls = [], set()
        for item in manual + reserved + references + [item for _, item in ranked]:
            if item["url"] not in urls:
                selected.append(item)
                urls.add(item["url"])
                if len(selected) == MAX_PAGES:
                    break

        results = {}
        with ThreadPoolExecutor(max_workers=12) as pool:
            futures = {}
            for index, item in enumerate(selected):
                hit = saved.get(item["url"])
                if hit is not None:
                    results[index] = hit
                else:
                    futures[pool.submit(fetch_page, item)] = index
            if checkpoint and results:
                checkpoint([results[i] for i in sorted(results)])
            for future in as_completed(futures):
                page = future.result()
                results[futures[future]] = page
                if cache:
                    cache.record(page)
                if checkpoint:
                    checkpoint([results[i] for i in sorted(results)])
        if cache:
            hits = sum(bool(p.get("cached")) for p in results.values())
            skipped = sum(bool(p.get("cooldown")) for p in results.values())
            print(f"Evidence: {len(futures)} fetched, {hits} cached, {skipped} on cooldown", flush=True)
        return [results[i] for i in sorted(results)]
