#!/usr/bin/env python3
"""Render a canonical bilingual daily-brief JSON document into site artifacts."""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any

try:
    from . import concept_plan, feed_coverage, newsletter, render_visuals, update_intelligence
except ImportError:
    import concept_plan
    import feed_coverage
    import newsletter
    import render_visuals
    import update_intelligence


ROOT = Path(__file__).resolve().parents[1]


def load(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"Missing file: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {path}: {exc}") from exc


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def esc(value: Any) -> str:
    return html.escape(str(value or ""), quote=True)


def loc(value: Any, lang: str, field: str) -> str:
    if not isinstance(value, dict) or not isinstance(value.get(lang), str) or not value[lang].strip():
        raise ValueError(f"Missing localized {field}.{lang}")
    return value[lang].strip()


def optional_loc(value: Any, lang: str) -> str:
    return value.get(lang, "").strip() if isinstance(value, dict) and isinstance(value.get(lang), str) else ""


def slug(value: str) -> str:
    value = value.lower().strip()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    return value.strip("-")[:80] or "concept"


LABELS = {
    "de": {
        "sources": "Quellen", "concept": "🧠 Konzept des Tages", "intuition": "Worum geht es?",
        "technical": "Wie funktioniert das?", "example": "Ein Beispiel aus dem Alltag", "practical": "Selbst ausprobieren",
        "next": "Was wir beobachten",
    },
    "en": {
        "sources": "Sources", "concept": "🧠 Concept of the Day", "intuition": "What is it?",
        "technical": "How does it work?", "example": "An everyday example", "practical": "Try it yourself",
        "next": "What we’re watching",
    },
}


EVIDENCE_LABELS = {
    "confirmed_primary": {"de": "Originalquelle", "en": "Primary source"},
    "confirmed_multiple": {"de": "Mehrfach belegt", "en": "Multiple sources"},
    "independent_reporting": {"de": "Unabhängig berichtet", "en": "Independent reporting"},
    "reported": {"de": "Medienbericht", "en": "Reported"},
    "vendor_claim": {"de": "Angabe des Anbieters", "en": "Vendor claim"},
    "early_signal": {"de": "Vorläufiger Befund", "en": "Preliminary finding"},
}


def source_links(sources: Any, lang: str, evidence: str | None = None) -> str:
    if not isinstance(sources, list) or not sources:
        return ""
    links = []
    for source in sources:
        if not isinstance(source, dict) or not source.get("url"):
            continue
        links.append(f'<a href="{esc(source["url"])}">{esc(source.get("label") or source["url"])}</a>')
    if not links:
        return ""
    label = EVIDENCE_LABELS[evidence][lang] if evidence else LABELS[lang]["sources"]
    return f'<div class="sources"><strong>{label}:</strong> ' + " · ".join(links) + "</div>"


def paragraphs(values: Any) -> str:
    if not isinstance(values, list):
        return ""
    return "\n".join(f"    <p>{esc(value)}</p>" for value in values if isinstance(value, str) and value.strip())


def story_html(story: dict[str, Any], lang: str) -> str:
    body = paragraphs(story["body"][lang])
    if category := story.get("security_type"):
        label = newsletter.SECURITY_LABELS[category][lang]
        body = f'    <p><strong data-security-type="{category}">{label}</strong> · {esc(story["body"][lang][0])}</p>'
    return "\n".join([
        '  <article class="story">',
        f'    <h3><a href="{esc(story["sources"][0]["url"])}">{esc(loc(story["title"], lang, "story.title"))}</a></h3>',
        body,
        *(render_visuals.figure(v, lang) for v in story.get("_visuals", [])),
        "    " + source_links(story["sources"], lang, story["evidence"]),
        "  </article>",
    ])


def news_section(kind: str, stories: list, lang: str, start: int) -> str:
    marker = ' data-edition="newsletter"' if start == 1 else ""
    anchor = ' id="ai-security"' if kind == "security" else ""
    section = newsletter.SECTIONS[kind]
    icon, label = (section.de if lang == "de" else section.en).split(" ", 1)
    return "\n".join([
        f'<section class="chapter news-{kind}"{marker}>',
        f'  <h2{anchor}><span class="editorial-icon" aria-hidden="true">{icon}</span>{esc(label)}</h2>',
        *(f'  <div id="story-{index}" class="news-item">\n{story_html(story, lang)}\n  </div>'
          for index, story in enumerate(stories, start)),
        "</section>",
    ])


def activity_html(activity, lang):
    heading, needs, action, result = (
        ("Heute ausprobieren", "Voraussetzung", "So geht’s", "Darauf achten") if lang == "de"
        else ("Try it today", "What you need", "What to do", "What to look for"))
    return "\n".join([
        '<section class="chapter try-today">',
        f'  <h2><span class="editorial-icon" aria-hidden="true">🧪</span>{heading}</h2>',
        '  <div class="story">',
        f'    <h3>{esc(activity["title"][lang])}</h3>',
        *(f'    <p><strong>{label}</strong> · {esc(activity[key][lang])}</p>'
          for key, label in (("requires", needs), ("action", action), ("result", result))),
        "    " + source_links(activity["sources"], lang),
        "  </div>",
        "</section>",
    ])


def concept_html(concept: dict[str, Any], lang: str) -> str:
    pieces = [
        '<section class="concept">',
        f'  <div class="section-kicker">{LABELS[lang]["concept"]}</div>',
        f'  <h2 class="concept-heading">{esc(loc(concept.get("title"), lang, "concept.title"))}</h2>',
    ]
    intuition = optional_loc(concept.get("intuition"), lang)
    if intuition:
        pieces.append(f'  <h3>{LABELS[lang]["intuition"]}</h3>\n  <p>{esc(intuition)}</p>')
    technical = concept.get("technical_depth", {}).get(lang, []) if isinstance(concept.get("technical_depth"), dict) else []
    if technical:
        pieces.append(f'  <h3>{LABELS[lang]["technical"]}</h3>')
        pieces.append(paragraphs(technical))
    example = optional_loc(concept.get("example"), lang)
    if example:
        pieces.append(f'  <h3>{LABELS[lang]["example"]}</h3>\n  <p>{esc(example)}</p>')
    code = concept.get("code")
    if isinstance(code, str) and code.strip():
        pieces.append(f"  <pre><code>{esc(code.strip())}</code></pre>")
    practical = optional_loc(concept.get("practical"), lang)
    if practical:
        pieces.append(f'  <h3>{LABELS[lang]["practical"]}</h3>\n  <p>{esc(practical)}</p>')
    pieces.extend(render_visuals.figure(v, lang) for v in concept.get("_visuals", []))
    pieces.append("  " + source_links(concept.get("sources"), lang))
    pieces.append("</section>")
    return "\n".join(piece for piece in pieces if piece.strip())


def forecast_history(brief, lang):
    audit = brief["research_audit"]
    updates = [r for r in audit.get("continuity_reviews", []) if r.get("kind") == "prediction" and r.get("outcome")]
    counts = audit.get("prediction_scorecard")
    if not counts or (not updates and date.fromisoformat(brief["date"]).weekday() != 6):
        return ""
    if lang == "de":
        title = "Was aus unseren Prognosen wurde"
        labels = {"confirmed": "Bestätigt", "falsified": "Widerlegt", "progress": "Fortschritt"}
        totals = ("Bisher insgesamt {confirmed} bestätigt, {falsified} widerlegt, {open} offen, "
                  "{progress} mit Fortschritt und {expired} abgelaufen.")
    else:
        title = "How our forecasts held up"
        labels = {"confirmed": "Confirmed", "falsified": "Falsified", "progress": "Progress"}
        totals = ("All forecasts to date include {confirmed} confirmed, {falsified} falsified, "
                  "{open} open, {progress} in progress and {expired} expired.")
    parts = ['<section class="chapter">', f'<div class="section-kicker">{title}</div>',
             '<article class="story">', f'<p>{totals.format(**counts)}</p>']
    for review in updates:
        summary = loc(review["summary"], lang, "prediction review")
        parts.append(f'<p><strong>{labels[review["outcome"]]}</strong> · {esc(summary)}</p>')
        parts.append(source_links(review["sources"], lang))
    return "\n".join([*parts, "</article>", "</section>"])


def render(brief: dict[str, Any], lang: str) -> str:
    labels = LABELS[lang]
    output = []
    start = 1
    for section in brief["sections"]:
        output.append(news_section(section["kind"], section["stories"], lang, start))
        start += len(section["stories"])
    if "try_today" in brief:
        output.append(activity_html(brief["try_today"], lang))
    output.extend([concept_html(brief["concept"], lang), forecast_history(brief, lang)])
    if brief["what_next"][lang]:
        output.extend([
            '<section class="chapter digest-outlook">',
            f'  <h2>{labels["next"]}</h2>',
            '  <ul>',
            *(f"    <li>{esc(item)}</li>" for item in brief["what_next"][lang]),
            '  </ul>',
            '</section>',
        ])
    return "\n".join(part for part in output if part) + "\n"


def render_weekly(review: dict[str, Any], lang: str) -> str:
    week = review.get("week")
    sections = review.get("sections")
    if not isinstance(week, str) or not isinstance(sections, list) or len(sections) < 3:
        raise ValueError("Sunday weekly_review needs week and at least three sections")
    output = [
        '<section class="briefing-intro">',
        f'  <span class="brief-label">WEEKLY INTELLIGENCE REVIEW · {esc(week)}</span>',
        f'  <h2>{esc(loc(review.get("headline"), lang, "weekly_review.headline"))}</h2>',
        f'  <p>{esc(loc(review.get("intro"), lang, "weekly_review.intro"))}</p>',
        "</section>",
    ]
    for section in sections:
        output.extend([
            f'<h2 class="chapter">{esc(loc(section.get("title"), lang, "weekly_review.section.title"))}</h2>',
            '<section class="story">',
            paragraphs(section.get("body", {}).get(lang, []) if isinstance(section.get("body"), dict) else []),
            "</section>",
        ])
    return "\n\n".join(part for part in output if part and str(part).strip()) + "\n"


def validate_brief(brief: dict[str, Any], expected_date: str | None) -> None:
    run_date = brief.get("date")
    if not isinstance(run_date, str):
        raise ValueError("Missing date")
    date.fromisoformat(run_date)
    if expected_date and run_date != expected_date:
        raise ValueError(f"Brief date {run_date} does not match expected {expected_date}")
    for lang in ("de", "en"):
        loc(brief.get("headline"), lang, "headline")
    if not isinstance(brief.get("concept"), dict):
        raise ValueError("Missing concept")
    if not isinstance(brief.get("tags"), list) or len(brief["tags"]) < 3:
        raise ValueError("At least three tags are required")
    if date.fromisoformat(run_date).weekday() == 6 and not isinstance(brief.get("weekly_review"), dict):
        raise ValueError("Sunday editions require weekly_review")


def update_metadata(brief: dict[str, Any]) -> None:
    run_date = brief["date"]
    de_path = f"briefings/{run_date}-de.html"
    en_path = f"briefings/{run_date}-en.html"
    updated_at = brief.get("updated_at") or datetime.now().astimezone().isoformat(timespec="seconds")
    write_json(ROOT / "data/latest.json", {"date": run_date, "de": de_path, "en": en_path, "updated_at": updated_at, "layout": "newsletter", "headline": brief["headline"]})

    archive_path = ROOT / "data/archive.json"
    archive = load(archive_path)
    archive = [item for item in archive if item.get("date") != run_date]
    archive.insert(0, {
        "date": run_date, "de": de_path, "en": en_path,
        "headline": brief["headline"], "tags": brief["tags"],
        "concept": brief["concept"]["title"],
    })
    write_json(archive_path, archive)

    covers_path = ROOT / "data/covers.json"
    covers = load(covers_path)
    cover = brief.get("cover") or {}
    covers[run_date] = {"layout": "newsletter"}
    if isinstance(cover.get("illustration"), dict):
        covers[run_date]["illustration"] = cover["illustration"]
    write_json(covers_path, covers)

    concept = brief["concept"]
    concepts_path = ROOT / "data/concepts.json"
    concepts_doc = load(concepts_path)
    records = concepts_doc.setdefault("concepts", [])
    concept_id = concept.get("id") or slug(concept["title"]["en"])
    previous = next((item for item in records if item.get("id") == concept_id), {})
    # The dated fragments contain one lesson. Replacing today's preview must
    # not leave a second card that would open the wrong explanation.
    records[:] = [item for item in records if item.get("id") != concept_id
                  and not (item.get("first_seen") == run_date and item.get("briefing", {}).get("de") == de_path)]
    records.append({
        "id": concept_id, "first_seen": previous.get("first_seen", run_date), "last_seen": run_date,
        "title": concept["title"], "summary": concept.get("summary") or concept.get("intuition"),
        "tags": concept.get("tags", []), "storylines": concept.get("storylines", []),
        "sources": [source["url"] for source in concept.get("sources", []) if isinstance(source, dict) and source.get("url")],
        "related_concepts": concept.get("related_concepts", []),
        **concept_plan.metadata(brief["research_audit"].get("lesson"), records),
        "briefing": {"de": de_path, "en": en_path},
    })
    write_json(concepts_path, concepts_doc)

    research = brief.get("research_audit")
    if not isinstance(research, dict):
        raise ValueError("research_audit must be an object")
    research.setdefault("date", run_date)
    research.setdefault("publish_decision", "publish")
    write_json(ROOT / f"data/research/{run_date}.json", research)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("--date", dest="expected_date")
    parser.add_argument("--approved", action="store_true", help="Require independent review and the complete current schema")
    args = parser.parse_args()
    try:
        brief = load(args.input)
        validate_brief(brief, args.expected_date)
        if args.approved:
            try:
                from .generate_daily import validate_draft
            except ImportError:
                from generate_daily import validate_draft
            provenance = load(args.input.parent / "provenance.json")
            lesson = provenance.get("lesson")
            validate_draft(brief, args.expected_date, set(provenance["retrieved_urls"]), lesson)
            feed_coverage.verify(brief["research_audit"].get("source_coverage", {}), args.input.parent, brief["date"])
            report = brief["research_audit"].get("red_team_report", {})
            if report.get("approved") is not True or report.get("issues") != []:
                raise ValueError("Independent review did not approve publication")
            if lesson and (brief["research_audit"].get("lesson") != lesson
                           or report.get("readability", {}).get("clear") is not True):
                raise ValueError("Missing lesson assignment or readability approval")
            predictions = update_intelligence.prepare_predictions(brief, ROOT)
            brief["research_audit"]["prediction_scorecard"] = predictions["scorecard"]
        render_visuals.materialize(brief, ROOT)
        stories = [story for section in brief["sections"] for story in section["stories"]]
        for visual in brief.get("visuals", []):
            if visual["target"] == "concept":
                brief["concept"].setdefault("_visuals", []).append(visual)
            elif visual["target"].startswith("story-"):
                stories[int(visual["target"].split("-")[1]) - 1].setdefault("_visuals", []).append(visual)
        for lang in ("de", "en"):
            output = ROOT / f"briefings/{brief['date']}-{lang}.html"
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(render(brief, lang), encoding="utf-8")
            if isinstance(brief.get("weekly_review"), dict):
                weekly = brief["weekly_review"]
                weekly_output = ROOT / f"weekly/{weekly['week']}-{lang}.html"
                weekly_output.parent.mkdir(parents=True, exist_ok=True)
                weekly_output.write_text(render_weekly(weekly, lang), encoding="utf-8")
        update_metadata(brief)
        if args.approved:
            update_intelligence.update(brief, ROOT, predictions)
        print(f"Rendered bilingual AI Daily Brief for {brief['date']}")
        return 0
    except (ValueError, KeyError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
