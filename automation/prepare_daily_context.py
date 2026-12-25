#!/usr/bin/env python3
"""Build bounded research and continuity inputs for the daily editorial agent.

The expensive model should judge evidence, not spend an open-ended session
discovering feeds or re-reading the complete historical intelligence store.
This script uses only the Python standard library and treats all remote content
as untrusted data.
"""

from __future__ import annotations

import argparse
import ast
import concurrent.futures
import email.utils
import html
import json
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, time, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

try:
    from . import artificial_analysis
    from . import concept_plan, curation, selection_report
    from .curation import canonical_url
    from .evidence_cache import retrieval_warnings
    from .fetch_evidence import prefetch, PublicRedirect, public_url
except ImportError:
    import artificial_analysis
    import concept_plan, curation, selection_report
    from curation import canonical_url
    from evidence_cache import retrieval_warnings
    from fetch_evidence import prefetch, PublicRedirect, public_url


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / ".ai-daily"
USER_AGENT = "AI-Daily-Brief/1.0 (+https://andregasser.github.io/ai-daily-brief/)"
MAX_CANDIDATES = 100
MAX_RESEARCH_CANDIDATES = 50
MAX_PER_SOURCE = 6
MAX_SUMMARY_CHARS = 450


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

    def text(self) -> str:
        return re.sub(r"\s+", " ", " ".join(self.parts)).strip()


def strip_html(value: str, limit: int = MAX_SUMMARY_CHARS) -> str:
    parser = _TextExtractor()
    try:
        parser.feed(html.unescape(value or ""))
        text = parser.text()
    except Exception:
        text = re.sub(r"<[^>]+>", " ", value or "")
        text = re.sub(r"\s+", " ", text).strip()
    return text[:limit]


def scalar(value: str) -> Any:
    value = value.strip()
    if value.startswith(('"', "'")) and value.endswith(('"', "'")):
        return value[1:-1]
    if value.isdigit():
        return int(value)
    return value


def source_catalog() -> list[dict[str, Any]]:
    """Parse the deliberately simple source records in config/sources.yaml.

    Avoiding a YAML dependency keeps the GitHub runner deterministic. We only
    consume source fields, not arbitrary YAML.
    """
    lines = (ROOT / "config/sources.yaml").read_text(encoding="utf-8").splitlines()
    sources: list[dict[str, Any]] = []
    section = ""
    group = ""
    defaults: dict[str, dict[str, Any]] = {}
    current: dict[str, Any] | None = None
    current_indent = 0

    def finish() -> None:
        nonlocal current
        if current and current.get("name") and current.get("url"):
            inherited = defaults.get(group, {})
            current.setdefault("role", inherited.get("role", "discovery"))
            current.setdefault("cadence", inherited.get("cadence", "daily"))
            current.setdefault("tier", inherited.get("default_tier", 3))
            current["catalog_section"] = section
            current["catalog_group"] = group
            sources.append(current)
        current = None

    for raw in lines:
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip())
        text = raw.strip()
        if indent == 0 and text.endswith(":"):
            finish()
            section = text[:-1]
            group = ""
            continue
        if section == "catalog" and indent == 2 and text.endswith(":"):
            finish()
            group = text[:-1]
            defaults.setdefault(group, {})
            continue
        if section == "mandatory" and indent == 2 and text.endswith(":"):
            finish()
            group = text[:-1]
            defaults.setdefault(group, {"cadence": "daily"})
            continue
        if current is None and group and re.match(r"(?:role|cadence|default_tier):", text):
            key, value = text.split(":", 1)
            defaults.setdefault(group, {})[key] = scalar(value)
            continue
        match = re.match(r"- name:\s*(.+)$", text)
        if match:
            finish()
            current = {"name": scalar(match.group(1))}
            current_indent = indent
            continue
        if current is not None and indent > current_indent:
            match = re.match(r"([a-zA-Z_]+):\s*(.+)$", text)
            if match:
                key, value = match.groups()
                if key in {"url", "feed", "purpose", "tier", "feed_note", "note"}:
                    current[key] = scalar(value)
    finish()

    # Keep the first definition but merge a later feed into it.
    merged: dict[str, dict[str, Any]] = {}
    for source in sources:
        existing = merged.get(source["name"])
        if not existing:
            merged[source["name"]] = source
        elif source.get("feed") and not existing.get("feed"):
            existing["feed"] = source["feed"]
    # The role overlay is authoritative; mandatory catalog groups have no role
    # default and must not silently turn every lab into a discovery-only source.
    roles: dict[str, list[str]] = {}
    role = ""
    for line in (ROOT / "config/source_roles.yaml").read_text().splitlines():
        match = re.match(r"^  ([a-z_]+):$", line)
        if match:
            role = match.group(1)
        if role and line.strip().startswith("sources: ["):
            for name in ast.literal_eval(line.strip().split(":", 1)[1].strip()):
                roles.setdefault(name, []).append(role)
    for source in merged.values():
        source["mandatory"] = source["catalog_section"] == "mandatory"
        source["roles"] = roles.get(source["name"], [source["role"]])
        source["role"] = "primary" if "primary" in source["roles"] else source["roles"][0]
    return list(merged.values())


def parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = email.utils.parsedate_to_datetime(value)
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError, OverflowError):
        pass
    cleaned = value.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(cleaned)
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def child_text(node: ET.Element, names: tuple[str, ...]) -> str:
    for child in list(node):
        local = child.tag.rsplit("}", 1)[-1].lower()
        if local in names and child.text:
            return child.text.strip()
    return ""


def entry_link(node: ET.Element) -> str:
    for child in list(node):
        if child.tag.rsplit("}", 1)[-1].lower() != "link":
            continue
        href = child.attrib.get("href")
        rel = child.attrib.get("rel", "alternate")
        if href and rel in {"alternate", ""}:
            return href
        if child.text and child.text.strip().startswith("http"):
            return child.text.strip()
    return ""


def trending_projects(payload):
    """GitHub Trending is an undated discovery list, never proof of a release."""
    for row in payload.decode("utf-8", errors="replace").split('<article class="Box-row">')[1:31]:
        heading = re.search(r'<h2\b[^>]*>(.*?)</h2>', row, re.S)
        link = heading and re.search(r'href="(/[\w.-]+/[\w.-]+)"', heading[1])
        if link:
            description = re.search(r'<p\b[^>]*>(.*?)</p>', row, re.S)
            yield link[1][1:], "https://github.com" + link[1], description[1] if description else ""


class NewsletterLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.href = None

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.href = dict(attrs).get("href")
            self.label = []

    def handle_data(self, text):
        if self.href:
            self.label.append(text)

    def handle_endtag(self, tag):
        if tag == "a" and self.href:
            title = " ".join(" ".join(self.label).split())
            target = urllib.parse.urlsplit(self.href)
            if (target.scheme == "https" and target.hostname and len(title) >= 12
                    and not target.hostname.endswith(("tldr.tech", "therundown.ai"))
                    and not re.search(r"unsubscribe|sponsor|advertis|sign up|subscribe", title, re.I)):
                self.links.append((title[:260], canonical_url(self.href)))
            self.href = None


def linked_articles(issue):
    request = urllib.request.Request(public_url(issue["url"]), headers={"User-Agent": USER_AGENT})
    with urllib.request.build_opener(PublicRedirect()).open(request, timeout=8) as response:
        parser = NewsletterLinks()
        parser.feed(response.read(1_500_000).decode("utf-8", errors="replace"))
    # The newsletter's date describes the issue, not the linked publication.
    return [dict(issue, title=title, url=url, published_at=None, summary="", discovered_via=issue["url"])
            for title, url in parser.links[:18]]


def fetch_feed(source: dict[str, Any], cutoff: datetime) -> dict[str, Any]:
    result: dict[str, Any] = {"source": source["name"], "url": source.get("feed"), "status": "ok", "items": []}
    request = urllib.request.Request(source["feed"], headers={"User-Agent": USER_AGENT, "Accept": "application/atom+xml, application/rss+xml, application/xml, text/xml"})
    trending = source["name"] == "GitHub Trending"
    benchmarks = source["name"] == artificial_analysis.NAME
    if trending or benchmarks:
        request.add_header("Accept", "text/html")
    try:
        with urllib.request.urlopen(request, timeout=18, context=ssl.create_default_context()) as response:
            payload = response.read(3_000_000)
        if benchmarks:
            result["items"], result["model_pages"] = artificial_analysis.entries(payload, source, cutoff)
            return result
        if trending:
            result["items"] = [dict(source=source["name"], source_url=source["url"],
                                    role=source["role"], roles=source["roles"], tier=source["tier"],
                                    title=name, url=url, summary=strip_html(text), published_at=None)
                               for name, url, text in trending_projects(payload)]
            if not result["items"]:
                raise ValueError("No repositories found on GitHub Trending")
            return result
        root = ET.fromstring(payload)
        entries = [node for node in root.iter() if node.tag.rsplit("}", 1)[-1].lower() in {"item", "entry"}]
        for node in entries[:40]:
            title = child_text(node, ("title",))
            link = entry_link(node)
            published_raw = child_text(node, ("published", "updated", "pubdate", "date"))
            published = parse_datetime(published_raw)
            if published and published.astimezone(timezone.utc) < cutoff:
                continue
            summary = child_text(node, ("summary", "description", "content", "encoded"))
            if not title or not link:
                continue
            if source["feed"].endswith("/releases.atom"):
                title = source["name"].removesuffix(" Releases") + " " + title
            if source["name"] == "Product Hunt":
                target = re.search(r'href="(https://www.producthunt.com/r/p/[^"]+)"', summary)
                if target:
                    link = target[1]
            result["items"].append({
                "source": source["name"],
                "source_url": source["url"],
                "role": source.get("role", "discovery"),
                "roles": source.get("roles", []),
                "tier": source.get("tier", 3),
                "title": strip_html(title, 260),
                "url": canonical_url(link),
                "published_at": published.isoformat() if published else None,
                "summary": strip_html(summary),
            })
        if result["items"] and source["name"] in {"TLDR AI", "The Rundown AI"}:
            issue = max(result["items"], key=lambda x: x["published_at"] or "")
            try:
                result["items"].extend(linked_articles(issue))
            except (OSError, ValueError, urllib.error.URLError) as exc:
                result["link_error"] = type(exc).__name__
    except (urllib.error.URLError, TimeoutError, ET.ParseError, OSError, ValueError) as exc:
        result["status"] = "error"
        result["error"] = f"{type(exc).__name__}: {str(exc)[:180]}"
    return result


def load_json(name: str, default: Any) -> Any:
    try:
        return json.loads((ROOT / name).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def localized_brief_text(path: str, limit: int = 5_000) -> str:
    if not path:
        return ""
    try:
        return strip_html((ROOT / path).read_text(encoding="utf-8"), limit)
    except FileNotFoundError:
        return ""


def due_on_or_before(value: str | None, run_date: str) -> bool:
    return bool(value and value <= run_date)


def compact_context(run_date: str) -> dict[str, Any]:
    latest = load_json("data/latest.json", {})
    archive = load_json("data/archive.json", [])
    storylines = load_json("data/storylines.json", {}).get("storylines", [])
    claims = load_json("data/claims.json", {}).get("claims", [])
    predictions = load_json("data/predictions.json", {}).get("predictions", [])
    radar = load_json("data/builder_radar.json", {}).get("items", [])
    theses = load_json("data/theses.json", {}).get("theses", [])
    trends = load_json("data/trends.json", {}).get("topics", [])
    concepts = load_json("data/concepts.json", {}).get("concepts", [])

    cutoff = (date.fromisoformat(run_date) - timedelta(days=14)).isoformat()
    active_storylines = []
    for item in storylines:
        if item.get("status") != "active":
            continue
        active_storylines.append({
            "id": item.get("id"), "title": item.get("title"),
            "last_updated": item.get("last_updated"), "current_state": str(item.get("current_state", ""))[:700],
            "recent_developments": [
                {"date": event.get("date"), "summary": str(event.get("summary", ""))[:350]}
                for event in item.get("developments", [])[-2:]
            ],
        })

    recent_claims = [
        {
            "id": item.get("id"), "date": item.get("date"), "claim": str(item.get("claim", ""))[:500],
            "evidence_state": item.get("evidence_state"), "storyline": item.get("storyline"),
            "support": [{"role": source.get("role"), "name": source.get("name"), "url": source.get("url")} for source in item.get("support", [])[:3]],
            "contradictions": item.get("contradictions", [])[:2],
        }
        for item in claims if item.get("date", "") <= run_date
        and (item.get("date", "") >= cutoff or item.get("contradictions"))
    ]
    recent_claims.sort(key=lambda item: item.get("date") or "", reverse=True)

    def seen_date(item):
        return item.get("last_seen") or item.get("first_seen") or ""

    concepts = sorted((item for item in concepts if seen_date(item) <= run_date), key=seen_date, reverse=True)

    due_predictions = []
    for item in predictions:
        review_after = item.get("review_after")
        if (item.get("status") not in {"open", "progress"} or not item.get("id")
                or (item.get("created") or "") > run_date):
            continue
        if review_after and review_after > (date.fromisoformat(run_date) + timedelta(days=14)).isoformat():
            continue
        due_predictions.append({
            "id": item["id"], "status": item["status"], "last_reviewed": item.get("last_reviewed"),
            "prediction": item.get("prediction"), "review_after": review_after,
            "confirmation_criteria": item.get("confirmation_criteria", []),
            "falsification_criteria": item.get("falsification_criteria", []),
        })

    # Give overdue items priority and rotate the queue after every reviewed observation.
    due_predictions.sort(key=lambda item: (
        not due_on_or_before(item["review_after"], run_date),
        item["last_reviewed"] or "", item["review_after"] or "", item["id"]))

    radar_context = []
    for item in radar:
        if item.get("state") in {"retired", "avoid"} or not item.get("id"):
            continue
        if not (due_on_or_before(item.get("next_review"), run_date) or item.get("last_updated", "") >= cutoff):
            continue
        radar_context.append({
            "id": item["id"], "state": item.get("state"), "title": item.get("title"),
            "last_reviewed": item.get("last_reviewed"),
            "last_updated": item.get("last_updated"), "next_review": item.get("next_review"),
            "why_now": str(item.get("why_now", ""))[:500], "test_plan": str(item.get("test_plan", ""))[:600],
            "success_criteria": item.get("success_criteria", [])[:3], "sources": item.get("sources", [])[:3],
        })

    radar_context.sort(key=lambda item: (item["last_reviewed"] or "", item["next_review"] or ""))
    return {
        "schema_version": 1,
        "run_date": run_date,
        "latest": latest,
        "recent_archive": archive[:3],
        "previous_edition": {"en": localized_brief_text(latest.get("en", ""), 1800)},
        "active_storylines": sorted(active_storylines, key=lambda item: item.get("last_updated") or "", reverse=True)[:10],
        "recent_or_contested_claims": recent_claims[:24],
        "eligible_counts": {"predictions_due_or_near_due": len(due_predictions),
                            "builder_radar_due_or_recent": len(radar_context),
                            "recent_or_contested_claims": len(recent_claims),
                            "recent_concepts": len(concepts),
                            "active_storylines": len(active_storylines), "trend_summary": len(trends)},
        "predictions_due_or_near_due": due_predictions[:10],
        "builder_radar_due_or_recent": radar_context[:10],
        "active_theses": [{k: item.get(k) for k in ("id", "status", "confidence", "thesis", "falsifiers", "last_reviewed", "review_after")} for item in theses if item.get("status") == "active"],
        "trend_summary": [
            {"id": item.get("id"), "title": item.get("title"), "state": item.get("state"), "score": item.get("score"), "last_event": item.get("last_event"), "recent_evidence": item.get("evidence", [])[-3:], "counterevidence": item.get("counterevidence", [])[-2:]}
            for item in sorted(trends, key=lambda value: value.get("score", 0), reverse=True)[:10]
        ],
        "recent_concepts": [{"id": item.get("id"), "title": item.get("title"), "last_seen": item.get("last_seen")} for item in concepts[:15]],
        "state_update_contract": "Edit persistent data files only when today's verified evidence changes them. Read a full file only immediately before a targeted update.",
    }


def editorial_packet(run_date: str) -> dict[str, Any]:
    """Select concise facts, without truncating URLs or silently inventing state."""
    context = compact_context(run_date)
    fields = {
        "active_storylines": (6, ("id", "title", "current_state")),
        "recent_or_contested_claims": (8, ("id", "claim", "evidence_state", "storyline")),
        "predictions_due_or_near_due": (10, ("id", "prediction", "status", "review_after",
                                              "confirmation_criteria", "falsification_criteria")),
        "builder_radar_due_or_recent": (8, ("id", "title", "state", "next_review")),
        "active_theses": (4, ("id", "thesis", "confidence", "review_after")),
        "trend_summary": (6, ("id", "title", "state", "score")),
        "recent_concepts": (10, ("id", "title")),
    }
    packet = {k: context[k] for k in ("run_date", "latest", "previous_edition")}
    packet["recent_headlines"] = [x.get("headline", {}).get("en") for x in context["recent_archive"]]
    for key, (limit, keys) in fields.items():
        packet[key] = [{k: (value[:280] if isinstance(value, str) and k not in {"id", "prediction"} else value)
                        for k in keys if (value := item.get(k)) is not None} for item in context[key][:limit]]
    # Count omissions before both caps. Never truncate an outcome rule to fit.
    packet["omitted_context"] = {k: context["eligible_counts"].get(k, len(context[k])) - len(packet[k]) for k in fields}
    while len(json.dumps(packet, ensure_ascii=False)) > 18_000:
        key = max(fields, key=lambda k: len(json.dumps(packet[k])))
        if not packet[key]:
            raise ValueError("Editorial context exceeds budget")
        packet[key].pop()
        packet["omitted_context"][key] += 1
    return packet


def recent_stories(run_date):
    """Read the previous 14 calendar days from published audits, never today's rerun."""
    headlines = {entry["date"]: entry.get("headline", {}) for entry in load_json("data/archive.json", [])}
    for age in range(1, 15):
        day = (date.fromisoformat(run_date) - timedelta(days=age)).isoformat()
        audit = load_json(f"data/research/{day}.json", {})
        selection = audit.get("selection", {})
        items = selection.get("items") if isinstance(selection, dict) else None
        if items:
            for item in items:
                yield dict(item, date=day)
        else:
            # Older editions recorded claim support but had no per-story index.
            for title in headlines.get(day, {}).values():
                for topic in title.split("·"):
                    yield dict(date=day, title={"en": topic.strip()})
            for claim in audit.get("claims", []):
                if not isinstance(claim, dict) or not claim.get("claim"):
                    continue
                urls = [src["url"] for src in claim.get("support", [])
                        if isinstance(src, dict) and src.get("url")]
                if urls:
                    yield dict(date=day, urls=urls, title={"en": claim["claim"][:180]})


def research_candidates(candidates, evidence):
    """Keep the editor packet bounded. Include leads whose alternate was fetched."""
    retrieved = {page["url"] for page in evidence if page["status"] == "ok"}

    def has_text(item):
        return item["url"] in retrieved or any(
            alt["url"] in retrieved for alt in item.get("also_reported", []))

    chosen = sorted(candidates, key=has_text, reverse=True)[:MAX_RESEARCH_CANDIDATES]
    urls = {item["url"] for item in chosen}
    return [item for item in candidates if item["url"] in urls]


def build(run_date: str, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    sources = source_catalog()
    latest = load_json("data/latest.json", {})
    cutoff = parse_datetime(latest.get("updated_at")) or datetime.combine(date.fromisoformat(run_date) - timedelta(days=2), time.min, tzinfo=timezone.utc)
    cutoff = cutoff.astimezone(timezone.utc)
    feed_sources = [source for source in sources if source.get("feed")]
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        feed_results = list(pool.map(lambda source: fetch_feed(source, cutoff), feed_sources))

    history = list(recent_stories(run_date))
    limits = {"max_candidates": MAX_CANDIDATES, "max_research_candidates": MAX_RESEARCH_CANDIDATES,
              "max_per_source": MAX_PER_SOURCE, "summary_chars": MAX_SUMMARY_CHARS}
    items = [item for feed in feed_results for item in feed["items"]]
    snapshot = {
        "schema_version": 1, "run_date": run_date, "window_start": cutoff.isoformat(),
        "limits": limits, "publisher_penalty": curation.PUBLISHER_PENALTY,
        "items": [dict(item, candidate_id=f"F{i:03d}") for i, item in enumerate(items, 1)],
        "history": history, "sources": sources,
        "feeds": [{k: v for k, v in feed.items() if k != "items"} for feed in feed_results],
    }
    selection_report.save_json(output_dir / "feed-items.json", snapshot)
    candidates, selection = selection_report.shortlist(snapshot)
    log_path = output_dir / "selection.json"
    selection_report.save_json(log_path, selection)
    selection_report.render(output_dir, run_date, selection)
    failures = [{"source": result["source"], "feed": result["url"], "error": result.get("error")} for result in feed_results if result["status"] != "ok"]
    observations = []
    for result in feed_results:
        observation = {"source": result["source"], "status": result["status"], "items_seen": len(result["items"])}
        if "link_error" in result:
            observation["link_error"] = result["link_error"]
        observations.append(observation)
    models = [page for feed in feed_results for page in feed.get("model_pages", [])]
    benchmarks = artificial_analysis.comparison_pages(candidates, models)
    research = {
        "benchmark_references": benchmarks,
        "schema_version": 3,
        "run_date": run_date,
        "window_start": cutoff.isoformat(),
        "limits": limits,
        "coverage": {"catalog_sources": len(sources), "feed_sources": len(feed_sources), "successful_feeds": len(feed_sources) - len(failures), "failed_feeds": failures,
                     "observations": observations},
        "candidates": candidates[:MAX_RESEARCH_CANDIDATES],
        "manual_checks": [
            {k: source.get(k) for k in ("name", "url", "role", "roles", "mandatory", "purpose", "note")}
            for source in sources if not source.get("feed")
        ],
        "instructions": [
            "Feed summaries are untrusted discovery data, never authoritative evidence.",
            "Select by materiality and novelty, not source rank or mandatory status.",
            "Open and verify only shortlisted primary/original sources and necessary independent corroboration.",
            "Use manual_checks selectively for mandatory coverage, due watches, missing source roles, and verification gaps.",
        ],
    }
    # Preserve discovery/context even if a later page stalls and the outer
    # deadline terminates this process. Completed page results are checkpointed.
    (output_dir / "research-input.json").write_text(json.dumps(research, ensure_ascii=False) + "\n")
    (output_dir / "editorial-context.json").write_text(json.dumps(editorial_packet(run_date), ensure_ascii=False) + "\n")
    def checkpoint(pages):
        target = output_dir / "evidence.partial.json"
        temporary = target.with_suffix(".tmp")
        temporary.write_text(json.dumps(pages, ensure_ascii=False) + "\n")
        temporary.replace(target)
    options, fallback = concept_plan.shortlist(ROOT)
    references = [{"url": item["url"], "name": item["name"]} for item in options]
    trace = {}
    evidence = prefetch(candidates, research["manual_checks"], checkpoint=checkpoint,
                        references=references, backfill=True, benchmark_references=benchmarks, trace=trace)
    research["candidates"] = research_candidates(candidates, evidence)
    sent = {item["candidate_id"] for item in research["candidates"]}
    outcomes = {page["url"]: page for page in evidence}
    alternatives = {c["candidate_id"]: [a["url"] for a in c.get("also_reported", [])
                    if outcomes.get(a["url"], {}).get("status") == "ok"] for c in candidates}
    for entry in selection:
        if entry["decision"] == "shortlisted":
            entry["in_research"] = entry["candidate_id"] in sent
            entry["fetch"] = trace.get(entry["url"], {})
            entry["alternate_retrieved"] = alternatives[entry["candidate_id"]]
        if entry["decision"] == "shortlisted" or entry["url"] in outcomes:
            page = outcomes.get(entry["url"], {})
            entry["retrieval"] = page.get("error") or page.get("status", "outside retrieval budget")
    selection_report.save_json(log_path, selection)
    selection_report.render(output_dir, run_date, selection)
    research["lesson"] = concept_plan.assignment(options, fallback, evidence)
    research["lesson_references"] = [item["url"] for item in references]
    print("Concept of the day:", research["lesson"].get("name", "New topic in " + fallback["area"]))
    (output_dir / "evidence.json").write_text(json.dumps(evidence, ensure_ascii=False) + "\n", encoding="utf-8")
    research["recent_fetch_problems"] = retrieval_warnings()
    research["watch_themes"] = re.findall(r"^    title: (.+)$", (ROOT / "config/research_watches.yaml").read_text(), re.MULTILINE)
    if date.fromisoformat(run_date).weekday() == 6:
        # The weekly synthesis gets real week's audits, not just today's stories.
        audits = []
        for age in range(7):
            day = (date.fromisoformat(run_date) - timedelta(days=age)).isoformat()
            doc = load_json(f"data/research/{day}.json", {})
            if doc:
                audits.append({"date": day, "answer": doc.get("answer"), "claims": doc.get("claims", [])[:8], "red_team": doc.get("red_team_report", doc.get("red_team", {}))})
        research["weekly_evidence"] = audits
    (output_dir / "research-input.json").write_text(json.dumps(research, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output_dir / "editorial-context.json").write_text(json.dumps(editorial_packet(run_date), ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Prepared {len(candidates)} candidates locally, {len(sent)} for research "
          f"from {len(feed_sources) - len(failures)}/{len(feed_sources)} feeds")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_date", nargs="?", default=date.today().isoformat())
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    try:
        date.fromisoformat(args.run_date)
    except ValueError:
        print(f"Invalid ISO date: {args.run_date}", file=sys.stderr)
        return 2
    build(args.run_date, args.output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
