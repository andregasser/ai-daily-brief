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
    from . import artificial_analysis
    from .curation import DISCOVERY_MINIMUM, ranking_score, security_event
    from .evidence_cache import host, open_cache
except ImportError:
    import artificial_analysis
    from curation import DISCOVERY_MINIMUM, ranking_score, security_event
    from evidence_cache import host, open_cache

MAX_PAGE_BYTES = 3_000_000
MAX_PAGES = 36
MAX_BACKFILL = 6
EXCERPT_CHARS = 5000
PASSAGE_MARKERS = (
    r"attempted questions|denominator|sample size|confidence interval|Stichprobe|Konfidenzintervall|Nenner",
    r"limitations?\b|excluding|excluded|caveats?|eligibility|restrictions|Einschränkung|ausgeschlossen",
    r"methodology|methods\b|participants|respondents|Methodik|Methoden|Teilnehmende|Befragte",
    r"results\b|findings\b|pricing|availability|Ergebnisse|Verfügbarkeit|Preisgestaltung",
)


SECURITY_PASSAGES = (
    r"affected versions?|fixed in|security (?:update|patch)|mitigation|workaround|remediation|"
    r"betroffene Version|Sicherheitsupdate|Schutzmassnahmen",
    r"actively exploited|in the wild|no evidence|confirmed incident|data exposed|"
    r"keine Hinweise|aktiv ausgenutzt",
)


BENCHMARK_PASSAGES = (
    r"intelligence index v(?:ersion )?\d",
    r"cost per (?:intelligence index )?task|per (?:1M|million) (?:input|output) tokens",
    r"time to first (?:answer )?token|output speed|tokens per second|tok/s",
)


def article_excerpt(text: str, *, security=False, benchmark=False, limit=EXCERPT_CHARS) -> str:
    """Keep the lead and selected supporting passages in order with explicit gaps."""
    if len(text) <= limit:
        return text
    gap = " […] "
    width = limit // 6 if benchmark else 950
    lead = limit // 2 if benchmark else 3100
    floor, before = (lead - 80, width // 3) if benchmark else (lead, 440)
    starts = []
    markers = SECURITY_PASSAGES + PASSAGE_MARKERS if security else PASSAGE_MARKERS
    if benchmark:
        markers = BENCHMARK_PASSAGES + PASSAGE_MARKERS
    for pattern in markers:
        regex = re.compile(pattern, re.IGNORECASE)
        if benchmark and regex.search(text, 0, lead):
            continue
        for match in regex.finditer(text, lead):
            start = min(len(text) - width, max(floor, match.start() - before))
            if all(abs(start - old) >= width for old in starts):
                starts.append(start)
                break
        if len(starts) == (3 if benchmark else 2):
            break
    if not starts:
        return text[:limit]
    # Spend unused space on the introduction. Merge overlaps so a paragraph
    # is never repeated or presented as the continuation of an unrelated one.
    end = limit - len(starts) * (width + len(gap))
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
                          final_url=response.url, text=article_excerpt(
                              text, security=item.get("discovery") == "security",
                              benchmark=artificial_analysis.is_report(response.url)),
                          truncated=len(text) > EXCERPT_CHARS)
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


def prefetch(candidates: list[dict], manual_checks: list[dict], checkpoint=None, *,
             references=(), backfill=False, benchmark_references=(), trace=None) -> list[dict]:
    # Use the same modest publisher penalty as discovery for accessible pages.
    references = list(references)
    with open_cache() as cache:
        warnings = cache.warnings() if cache else {}
        manual = [x for x in manual_checks if x.get("mandatory")]
        pages = {item["url"]: item for item in candidates}
        for item in benchmark_references:
            pages.setdefault(item["url"], item)
        saved = {url: cache.lookup(item) for url, item in pages.items()} if cache else {}
        slots_by_url = {}
        rounds = {}
        ranked = []
        for item in candidates:
            source = item.get("source") or item["url"]
            hit = saved.get(item["url"])
            paused = bool(hit and hit.get("cooldown"))
            unreliable = hit is None and host(item["url"]) in warnings
            # A paused article must not displace an accessible one from the same publisher.
            # Google News RSS redirects rarely yield article text. Leave them for
            # the editor to resolve through the limited web search.
            proxy = host(item["url"]) == "news.google.com"
            group = (source, paused, unreliable, proxy)
            rank = rounds.get(group, 0)
            rounds[group] = rank + 1
            priority = ranking_score(item.get("score", 0), rank)
            if trace is not None:
                trace[item["url"]] = dict(priority=priority, cooldown=paused, unreliable=unreliable, proxy=proxy)
            ranked.append(((paused, unreliable, proxy, item.get("low_priority", False), -priority, rank,
                            item.get("role") != "primary"), item))
        ranked.sort(key=lambda pair: pair[0])
        # Reserve up to a quarter of feed slots for different independent
        # publishers. Unused slots return to the normal ranking.
        available = MAX_PAGES - len({item["url"] for item in manual})
        reserved = []
        used_hosts = {host(item["url"]) for item in manual}
        for role in ("journalism", "contrarian", "journalism")[:max(0, available // 4)]:
            for (paused, unreliable, proxy, *_), item in ranked:
                domain = host(item["url"])
                if (not paused and not unreliable and not proxy and domain not in used_hosts
                        and role in (item.get("roles") or [item.get("role")])):
                    reserved.append(item)
                    slots_by_url[item["url"]] = role
                    used_hosts.add(domain)
                    break
        # Include security advisories from labs even when their landing page is mandatory.
        # Count security journalism already selected. Never evict lesson references.
        security_hosts = {host(x["url"]) for x in reserved if x.get("discovery") == "security"}
        security_leads = [pair for pair in ranked if pair[1].get("discovery") == "security"]
        security_leads.sort(key=lambda pair: security_event(pair[1]), reverse=True)
        for (paused, unreliable, proxy, *_), item in security_leads:
            if len(security_hosts) >= 4 or available <= len(references) + len(reserved):
                break
            domain = host(item["url"])
            if not (paused or unreliable or proxy) and domain not in security_hosts:
                reserved.append(item)
                used_hosts.add(domain)
                security_hosts.add(domain)
                slots_by_url[item["url"]] = "security"
        # Prioritise transferable discoveries. Return unused slots to ordinary ranking.
        # Stay within the existing page budget and preserve lesson references.
        for discovery, threshold in DISCOVERY_MINIMUM.items():
            if available <= len(references) + len(reserved):
                break
            if any(item.get("discovery") == discovery for item in reserved):
                continue
            for (paused, unreliable, proxy, low, *_), item in ranked:
                if (item.get("discovery") == discovery and item.get("score", 0) >= threshold
                        and not (paused or unreliable or proxy or low)):
                    reserved.append(item)
                    slots_by_url[item["url"]] = discovery
                    break
        # Matching model references and new reports share one allocation.
        def available_benchmark(item):
            hit = saved.get(item["url"])
            return not (hit and hit.get("cooldown")) and (hit is not None or host(item["url"]) not in warnings)

        reports = artificial_analysis.picks(
            c for c in candidates if c.get("benchmark_kind") and available_benchmark(c))
        slots = min(artificial_analysis.RESERVED, available - len(references) - len(reserved))
        for item in [*benchmark_references, *reports]:
            if slots <= 0:
                break
            if available_benchmark(item) and item["url"] not in {p["url"] for p in reserved}:
                reserved.append(pages[item["url"]])
                slots_by_url[item["url"]] = "benchmark"
                slots -= 1
        selected, urls = [], set()
        for item in manual + reserved + references + [item for _, item in ranked]:
            if item["url"] not in urls:
                selected.append(item)
                urls.add(item["url"])

        results = {}

        def batch(pool, items, *, refresh=False):
            futures = {}
            for index, item in enumerate(items, len(results)):
                if trace is not None and item["url"] in trace:
                    slot = "backfill" if refresh else slots_by_url.get(item["url"], "ranking")
                    trace[item["url"]].update(position=index + 1, slot=slot)
                hit = saved.get(item["url"])
                if cache and (refresh or item["url"] not in saved):
                    hit = cache.lookup(item)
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

        with ThreadPoolExecutor(max_workers=12) as pool:
            batch(pool, selected[:MAX_PAGES])
            if backfill:
                failed = [p["url"] for p in results.values() if p["status"] != "ok"]
                # Prefer a different report on the same event, then the next ranked item.
                alternatives = [alt for item in candidates if item["url"] in failed
                                for alt in item.get("also_reported", [])]
                extras = []
                attempted = {page["url"] for page in results.values()}
                needed = sum(item["url"] in failed for item in candidates)
                for item in alternatives + selected[MAX_PAGES:]:
                    if len(extras) >= min(needed, MAX_BACKFILL):
                        break
                    if item["url"] not in attempted:
                        extras.append(item)
                        attempted.add(item["url"])
                if extras:
                    batch(pool, extras, refresh=True)
        if cache:
            hits = sum(bool(p.get("cached")) for p in results.values())
            skipped = sum(bool(p.get("cooldown")) for p in results.values())
            print(f"Evidence: {len(results)-hits-skipped} fetched, {hits} cached, {skipped} on cooldown", flush=True)
        return [results[i] for i in sorted(results)]
