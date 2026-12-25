#!/usr/bin/env python3
"""Validate the minimum publishing contract for one AI Daily Brief edition."""

from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path


try:
    from . import feed_coverage, newsletter
except ImportError:
    import feed_coverage, newsletter


ROOT = Path(__file__).resolve().parents[1]


def load_json(relative_path: str):
    path = ROOT / relative_path
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise AssertionError(f"Missing required file: {relative_path}") from exc
    except json.JSONDecodeError as exc:
        raise AssertionError(f"Invalid JSON in {relative_path}: {exc}") from exc


def contains_path(value, expected: str) -> bool:
    if isinstance(value, str):
        return value == expected
    if isinstance(value, list):
        return any(contains_path(item, expected) for item in value)
    if isinstance(value, dict):
        return any(contains_path(item, expected) for item in value.values())
    return False


def validate_digest(html: str, path: str) -> None:
    """Check the rendered news order and sourcing, independent of markup size."""
    if not html.startswith('<section class="executive" data-edition="digest">'):
        raise AssertionError(f"Overview must come first: {path}")
    overview = html.split("</section>", 1)[0]
    links = re.findall(r'href="#story-(\d+)"', overview)
    if (links not in (["1", "2", "3"], ["1", "2", "3", "4"])
            or len(links) != overview.count('<h3 class="signal-title">')):
        raise AssertionError(f"Missing or unordered summary links: {path}")
    sections = re.findall(r'<section class="chapter news-(\w+)">(.*?)</section>', html, re.S)
    if [kind for kind, _ in sections] != ["lead", "news", "short"]:
        raise AssertionError(f"Missing or unordered news sections: {path}")
    number = 0
    for (kind, section), allowed in zip(sections, ((1,), (2, 3), range(1, 6))):
        stories = re.findall(r'<div id="story-(\d+)" class="news-item">\s*'
                             r'<article class="story">(.*?)</article>', section, re.S)
        if len(stories) not in allowed:
            raise AssertionError(f"Wrong number of {kind} stories: {path}")
        for anchor, story in stories:
            number += 1
            if (anchor != str(number) or not re.search(r'<h3>[^<]+</h3>', story)
                    or not re.search(r'<p>[^<]+</p>', story)
                    or not re.search(r'<div class="sources">.*?href="https?://', story)):
                raise AssertionError(f"Incomplete or unsourced story {number}: {path}")
    concept = '<section class="concept">'
    if html.count(concept) != 1 or html.index(concept) < html.index('class="chapter news-short"'):
        raise AssertionError(f"Expected one practical lesson: {path}")


def validate_newsletter(html: str, path: str, language=None):
    sections = re.findall(r'<section class="chapter news-(\w+)"( data-edition="newsletter")?>(.*?)</section>', html, re.S)
    if (not html.startswith('<section class="chapter news-') or not sections or not sections[0][1]
            or html.count('data-edition="newsletter"') != 1 or 'class="executive"' in html):
        raise AssertionError(f"Expected newsletter to open directly with news: {path}")
    counts, number = [], 0
    for kind, _, section in sections:
        if kind == "security" and '<h2 id="ai-security">' not in section:
            raise AssertionError(f"Missing AI Security heading: {path}")
        stories = re.findall(r'<div id="story-(\d+)" class="news-item">\s*'
                             r'<article class="story">(.*?)</article>', section, re.S)
        counts.append((kind, len(stories)))
        for anchor, story in stories:
            number += 1
            title = re.search(r'<h3><a href="(https?://[^"]+)">[^<]+</a></h3>', story)
            source = re.search(r'<div class="sources">.*?<a href="([^"]+)"', story)
            if kind == "security":
                tag = re.search(r'<p><strong data-security-type="(\w+)">([^<]+)</strong> · [^<]+</p>', story)
                labels = newsletter.SECURITY_LABELS.get(tag[1], {}) if tag else {}
                if not tag or tag[2] not in labels.values() or (language and labels.get(language) != tag[2]):
                    raise AssertionError(f"Missing or incorrect AI Security label: {path}")
            elif 'data-security-type=' in story or not re.search(r'<p>[^<]+</p>', story):
                raise AssertionError(f"Invalid story body {number}: {path}")
            if anchor != str(number) or not title or not source or title[1] != source[1]:
                raise AssertionError(f"Incomplete or unsourced item {number}: {path}")
    # Published newsletters used "news" for the first slot before the split.
    # Keep their original labels and counts for the bilingual comparison.
    newsletter.check_order([("models" if kind == "news" else kind, count) for kind, count in counts])
    concept = '<section class="concept">'
    if (html.count(concept) != 1 or html.index(concept) < html.rindex('class="chapter news-')
            or number != html.count('class="news-item"')):
        raise AssertionError(f"Expected news followed by a practical lesson: {path}")
    activity = '<section class="chapter try-today">'
    if activity in html:
        start = html.index(activity)
        block = html[start:].split("</section>", 1)[0]
        if (html.count(activity) != 1 or not html.rindex('class="chapter news-') < start < html.index(concept)
                or not re.search(r'<h3>[^<]+</h3>', block)
                or len(re.findall(r'<p><strong>[^<]+</strong> · [^<]+</p>', block)) != 3
                or not re.search(r'<div class="sources">.*?href="https?://', block)):
            raise AssertionError(f"Incomplete or misplaced try_today: {path}")
        counts.append(("try_today", 1))
    return counts


def validate_html(relative_path: str, language: str):
    path = ROOT / relative_path
    if not path.is_file():
        raise AssertionError(f"Missing briefing: {relative_path}")

    html = path.read_text(encoding="utf-8")
    counts = None
    if 'data-edition="newsletter"' in html:
        counts = validate_newsletter(html, relative_path, language)
        # A translation must never silently turn a lab finding into a live incident.
        counts = (counts, re.findall(r'data-security-type="(\w+)"', html))
    elif 'data-edition="digest"' in html:
        validate_digest(html, relative_path)
    elif len(html) < 8_000:
        raise AssertionError(f"Briefing is unexpectedly short: {relative_path}")
    if re.search(r"(?:TODO|TBD|PLACEHOLDER)", html, re.IGNORECASE):
        raise AssertionError(f"Placeholder text found in {relative_path}")
    if len(re.findall(r'href=["\']https?://', html)) < 5:
        raise AssertionError(f"Fewer than five external source links in {relative_path}")

    language_markers = {
        "de": ("Warum relevant", "Quellen"),
        "en": ("Why it matters", "Sources"),
    }
    if not any(marker.lower() in html.lower() for marker in language_markers[language]):
        raise AssertionError(f"Expected {language.upper()} editorial markers in {relative_path}")
    return counts


def main() -> int:
    run_date = sys.argv[1] if len(sys.argv) > 1 else date.today().isoformat()
    try:
        date.fromisoformat(run_date)
    except ValueError as exc:
        raise AssertionError(f"Expected ISO date, got {run_date!r}") from exc

    de_path = f"briefings/{run_date}-de.html"
    en_path = f"briefings/{run_date}-en.html"
    if validate_html(de_path, "de") != validate_html(en_path, "en"):
        raise AssertionError("The translated newsletter sections do not match")

    latest = load_json("data/latest.json")
    if not contains_path(latest, de_path) or not contains_path(latest, en_path):
        raise AssertionError("data/latest.json does not point to both current editions")

    archive = load_json("data/archive.json")
    if not contains_path(archive, de_path) or not contains_path(archive, en_path):
        raise AssertionError("data/archive.json does not contain both current editions")

    research_path = f"data/research/{run_date}.json"
    research = load_json(research_path)
    if not contains_path(research, run_date):
        raise AssertionError(f"{research_path} does not identify the run date")

    coverage = research.get("source_coverage", {})
    feed_coverage.validate(coverage)
    metrics = load_json("data/source_metrics.json")
    recorded = metrics.get("pipeline_observations", {}).get(run_date, [])
    if recorded != coverage.get("observations", []):
        raise AssertionError("Feed observations differ between research audit and source metrics")

    covers = load_json("data/covers.json")
    if run_date >= "2026-09-30":
        review = research.get("red_team_report", {})
        if review.get("approved") is not True or review.get("issues") != [] or not review.get("checks"):
            raise AssertionError("Independent editorial review is missing or has unresolved issues")
        if research.get("publish_decision") != "publish" or not research.get("claims"):
            raise AssertionError("Missing publication decision or claim-level evidence")
        if research.get("lesson"):
            if review.get("readability", {}).get("clear") is not True:
                raise AssertionError("Missing readability approval")
            entries = [item for item in load_json("data/concepts.json")["concepts"]
                       if item.get("first_seen") == run_date]
            lesson = research["lesson"]
            if (len(entries) != 1 or entries[0].get("area") != lesson["area"]
                    or (lesson.get("id") and entries[0]["id"] != lesson["id"])):
                raise AssertionError("Concept library and lesson assignment disagree")
        illustration = covers.get(run_date, {}).get("illustration", {})
        for lang in ("de", "en"):
            src = illustration.get("src", {})
            src = src.get(lang) if isinstance(src, dict) else src
            if illustration and (not src or not src.startswith("assets/illustrations/") or not (ROOT / src).is_file()):
                raise AssertionError(f"Missing {lang} cover illustration")
            fragment = (ROOT / f"briefings/{run_date}-{lang}.html").read_text()
            for image in re.findall(r'<img[^>]+src="([^"]+)"', fragment):
                if not image.startswith("assets/illustrations/") or not (ROOT / image).is_file():
                    raise AssertionError("Missing generated diagram: " + image)
            expected = sum(v.get("target") != "cover" for v in research.get("visual_plan", []))
            if fragment.count('class="editorial-visual ') != expected:
                raise AssertionError("Rendered graphics do not match the editorial visual plan")
    print(f"Validated AI Daily Brief publishing contract for {run_date}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (AssertionError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
