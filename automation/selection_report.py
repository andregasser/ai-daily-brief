"""Local editorial audit. Never publish the input snapshot or the candidate ledger."""
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
import html
import json
import re

try:
    from . import curation, newsletter
except ImportError:
    import curation, newsletter


HIGH_SCORE = 70
REASONS = {
    "selected": "Ausgewählt",
    "low_relevance": "Wenig relevant",
    "too_specialized": "Zu spezialisiert",
    "low_novelty": "Wenig Neues",
    "tip_only": "Tipp ohne Nachrichtenwert",
    "product_niche": "Nur für einzelne Produktnutzer",
    "already_covered": "Bereits behandelt",
    "insufficient_evidence": "Belege fehlen",
    "unverified_date": "Datum ungeklärt",
    "duplicate": "Gleiches Ereignis",
    "better_alternative": "Stärkere Alternative",
}

GUIDE = """
Include a local decisions array even when publish=false. Return exactly one row for
each candidate_id in research.candidates, with no additional IDs. Use compact rows:
["F123","selected","story-id"] for each lead you selected. Use the exact unique id
from stories, even if verification led to a different source URL. For all others use
["F124","reason_code"] or ["F124","reason_code","short specific German explanation"].
Give the short explanation for strong near misses (score >=%d). Do not repeat these
rows or candidate IDs in rejected. Keep the usual concise title and reason for material
near misses in rejected. Use string IDs for stories. Allowed rejection codes:
""" % HIGH_SCORE + ", ".join(list(REASONS)[1:]) + ". Budget up to 4000 extra characters for decisions only."


def check_story_ids(stories):
    if not isinstance(stories, list) or not all(
            isinstance(s, dict) and isinstance(s.get("id"), str) for s in stories):
        raise ValueError("Invalid research story IDs")
    story_ids = {story["id"] for story in stories}
    if len(story_ids) != len(stories) or not all(i.strip() for i in story_ids):
        raise ValueError("Missing or duplicate research story IDs")
    return story_ids


def validate(rows, candidates, stories):
    """Validate exact coverage and preserve the link even when a citation changes."""
    expected = {item["candidate_id"]: item for item in candidates}
    if len(expected) != len(candidates):
        raise ValueError("Duplicate input candidate ID")
    story_ids = check_story_ids(stories)
    if not isinstance(rows, list):
        raise ValueError("Missing decisions array")
    decisions = {}
    for row in rows:
        if (not isinstance(row, list) or len(row) not in (2, 3)
                or not all(isinstance(x, str) and x.strip() for x in row)):
            raise ValueError("Invalid decision row")
        key, code, *detail = row
        if key not in expected or key in decisions:
            raise ValueError(f"Unknown or duplicate candidate ID {key!r}")
        if code not in REASONS:
            raise ValueError(f"Invalid decision for {key}")
        value = {"code": code}
        if code == "selected":
            if not detail or detail[0] not in story_ids:
                raise ValueError(f"Missing or unknown story ID for {key}")
            value["story_id"] = detail[0]
        elif detail:
            value["reason"] = detail[0]
        elif expected[key].get("score", 0) >= HIGH_SCORE:
            raise ValueError(f"Missing explanation for strong candidate {key}")
        decisions[key] = value
    if expected.keys() != decisions.keys():
        raise ValueError("Missing candidate decisions: " + ", ".join(sorted(expected.keys() - decisions.keys())))
    return decisions


def candidate_index(candidates):
    return {"candidates": [{k: c.get(k) for k in ("candidate_id", "title", "url", "score")}
                           for c in candidates]}


def read_decisions(client, dossier, candidates, stage):
    """Only ask again on a malformed ledger. Never regenerate the articles here."""
    rows = dossier.pop("decisions", None)
    stories = dossier.get("stories", [])
    # A decision-only correction cannot fix invalid story objects.
    check_story_ids(stories)
    try:
        return validate(rows, candidates, stories)
    except ValueError as error:
        inputs = {
            "error": str(error)[:500],
            "research": candidate_index(candidates),
            "stories": [{k: s.get(k) for k in ("id", "title", "sources")} for s in stories],
            "rejected": dossier.get("rejected", []), "previous_decisions": rows,
        }
        repair = client.call(stage, "Repair only the decisions ledger. Return {decisions: [...]}. "
                             "Use the supplied research. Do not invent evidence or new stories. "
                             "When evidence is missing use insufficient_evidence." + GUIDE,
                             inputs, seconds=120, search=False)
        return validate(repair.get("decisions"), candidates, stories)


def save(path, text):
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(text, encoding="utf-8")
    temp.replace(path)


def save_json(path, data):
    save(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def shortlist(snapshot):
    limits = snapshot["limits"]
    return curation.shortlist(snapshot["items"], snapshot["history"],
                              limits["max_candidates"], limits["max_per_source"])


FILTERS = {
    "duplicate URL": "Doppelte URL", "same event": "Gleiches Ereignis",
    "already covered": "Bereits behandelt", "invalid article URL": "Ungültige URL",
    "no clear AI connection": "Kein klarer KI-Bezug",
    "no clear AI security connection": "Kein klarer Bezug zu KI-Sicherheit",
    "source limit": "Quellenlimit", "shortlist limit": "Limit der Vorauswahl",
}
FACTORS = {"relevance": "Relevanz", "novelty": "Neuigkeit", "surprise": "Überraschung",
           "practical": "Praxisnutzen", "impact": "Auswirkung"}


def clean(value):
    # Feed titles, URLs and model text are untrusted in both Markdown and terminals.
    text = " ".join(str(value).split())
    text = re.sub(r"[\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]", "", text)
    return re.sub(r"([\\|\[\]*`])", r"\\\1", html.escape(text, quote=False))


def source_counts(entries, feeds, decisions, approved):
    def empty(status="ok"):
        return dict(status=status, items=0, shortlisted=0, submitted=0, duplicates=0, selected=0, approved=0)

    stats = {feed["source"]: empty(feed["status"]) for feed in feeds}
    for item in entries:
        row = stats.setdefault(item["source"], empty())
        row["items"] += 1
        row["shortlisted"] += item["decision"] == "shortlisted"
        row["submitted"] += bool(item.get("in_research"))
        row["duplicates"] += "grouped_id" in item
        link = decisions.get(item["candidate_id"], {})
        row["selected"] += link.get("code") == "selected"
        row["approved"] += link.get("story_id") in approved
    return stats


def previous_days(output, run_date):
    """Count only the most recently approved run per prior Zurich run date."""
    day = date.fromisoformat(run_date)
    if output.parent.parent.name != run_date or not output.parent.name.startswith("run."):
        return
    for age in range(1, 15):
        key = (day - timedelta(days=age)).isoformat()
        folder = output.parent.parent.parent / key
        latest = None
        for path in folder.glob("run.*/.ai-daily/selection-review.json"):
            try:
                report = json.loads(path.read_text(encoding="utf-8"))
                if report.get("run_date") != key or not isinstance(report.get("approved"), list):
                    continue
                stats = report["source_stats"]
                if not all(isinstance(v, dict) and isinstance(v.get("approved", 0), int)
                           for v in stats.values()):
                    continue
                timestamp = path.stat().st_mtime_ns
                if latest is None or latest[0] < timestamp:
                    latest = (timestamp, stats)
            except (OSError, ValueError, AttributeError, KeyError, TypeError):
                continue
        if latest:
            yield latest[1]


def source_table(output, run_date, stats, reviewed, complete):
    days = list(previous_days(output, run_date))
    hits = Counter(name for day in days for name, row in day.items() if row.get("approved"))
    lines = ["## Quellenstatistik", "",
             "Gezählt werden Feed-Einträge ihrer ursprünglichen Quelle. Mehrere können dieselbe Meldung stützen.",
             f"Vortage zählt Tage mit mindestens einem freigegebenen Beitrag in den letzten 14 Tagen. "
             f"Für {len(days)} Tage liegt ein lokaler Bericht mit Freigabe vor.", "",
             "| Quelle | Eingang | Doppelt | Vorauswahl | An Codex | Gewählt | Freigegeben | Vortage |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for name in sorted(stats, key=lambda n: (-stats[n]["approved"], -stats[n]["submitted"], n)):
        row = stats[name]
        source = clean(name) + (" (Fehler)" if row.get("status", "ok") != "ok" else "")
        values = [row["items"], row["duplicates"], row["shortlisted"], row["submitted"],
                  row["selected"] if reviewed else "–", row["approved"] if complete else "–",
                  hits[name] if days else "–"]
        lines.append(f"| {source} | " + " | ".join(map(str, values)) + " |")
    return lines


def details(item):
    fetch = item.get("fetch", {})
    rules = item["rules"]
    points = " · ".join(f"{label} {item['points'][key]}" +
                        (f" ({clean(rules[key])})" if rules.get(key) else "")
                        for key, label in FACTORS.items())
    matches = ", ".join(f"{key}={clean(value)}" for key, value in item["matches"].items())
    order = [f"Rohplatz {item['raw_rank']}", f"Platz {item['source_round']} bei {clean(item['publisher'])}",
             f"{item['score']} − {item['penalty']} = {item['ranking_score']} Punkte"]
    if item.get("priority_slot"):
        order.append("reservierter Platz für " + item["priority_slot"])
    if item.get("limited_scope"):
        order.append("Begrenzter Nutzen · " + clean(item["limited_scope"]))
    if item.get("low_priority"):
        order.append("nachrangig")
    if item.get("previous"):
        order.append("früherer Beitrag " + clean(item["previous"].get("date", "")))
    retrieval = item.get("retrieval", "offen")
    status = {"ok": "Text vorhanden", "outside retrieval budget": "ausserhalb des Abrufbudgets"}
    page = [clean(status.get(retrieval, retrieval))]
    if fetch:
        page.append(f"Priorität {fetch['priority']}")
        if "position" in fetch:
            page.append(f"Platz {fetch['position']} ({clean(fetch['slot'])})")
        page.extend(k for k in ("cooldown", "unreliable", "proxy") if fetch[k])
    if item.get("alternate_retrieved"):
        page.append("Alternativbericht vorhanden")
    return [f"### {item['candidate_id']} · Rang {item['rank']} · {clean(item['title'])}", "",
            "- " + clean(item["url"]), "- " + points,
            "- Merkmal " + clean(item["signal"] or "–") + " · Treffer " + (matches or "–"),
            "- " + " · ".join(order), "- Abruf " + " · ".join(page), ""]


def render(output, run_date, entries, report=None):
    report = report if report is not None else {}
    snapshot = output / "feed-items.json"
    metadata = json.loads(snapshot.read_text()) if snapshot.exists() else {}
    feeds = metadata.get("feeds", [])
    decisions = report.get("decisions", {})
    picks = {s["id"]: s for s in report.get("research_picks", []) if isinstance(s["id"], str)}
    approved = {s["story_id"]: s for s in report.get("approved", [])}
    reviewed = "decisions" in report and not report.get("error")
    complete = "approved" in report
    ranked = sorted((e for e in entries if e["decision"] == "shortlisted"), key=lambda e: e["rank"])
    counts = Counter(e["decision"] for e in entries)
    sent = sum(bool(e.get("in_research")) for e in ranked)
    selected = sum(d["code"] == "selected" for d in decisions.values())
    stats = source_counts(entries, feeds, decisions, approved)
    report["source_stats"] = stats
    status = ("Redaktionell freigegeben. Die Veröffentlichung wird separat geprüft." if complete else
              "Recherche abgeschlossen. Keine redaktionelle Freigabe dokumentiert." if reviewed else
              "Vorauswahl. Entscheidungen der Recherche stehen aus.")
    lines = [f"# Themenauswahl · {run_date}", "", report.get("error", status), "",
             "## Auswahlstatistik", "",
             f"- {len(entries)} Feed-Einträge eingelesen und bewertet",
             f"- {len(entries) - len(ranked)} vor der Recherche aussortiert oder zusammengefasst"]
    if feeds:
        ok = sum(feed["status"] == "ok" for feed in feeds)
        lines.insert(-2, f"- {ok} von {len(feeds)} Feeds erfolgreich gelesen")
    lines.extend(f"  - {FILTERS[k]} · {n}" for k, n in counts.most_common() if k in FILTERS)
    lines.append(f"- {len(ranked)} in der Vorauswahl")
    if any("in_research" in e for e in ranked):
        lines.append(f"- {sent} für Codex vorbereitet, {len(ranked) - sent} ausserhalb des Recherchebudgets")
    if any("retrieval" in e for e in ranked):
        retrieved = sum(e.get("retrieval") == "ok" or bool(e.get("alternate_retrieved")) for e in ranked)
        lines.append(f"- {retrieved} Themen mit abgerufenem Text aus der Vorauswahl oder einem Alternativbericht")
    if reviewed:
        lines.extend([f"- {len(decisions)} von Codex bewertet, {selected} ausgewählt, {len(decisions) - selected} abgelehnt",
                      f"- {len(picks)} Meldungen nach Prüfung der Recherche"])
    if report.get("decision_repair"):
        lines.append("- Codex hat die Entscheidungsliste in einem separaten Schritt ergänzt oder korrigiert.")
    if complete:
        lines.append(f"- {len(approved)} Meldungen redaktionell freigegeben")

    def outcome(e):
        if e["decision"] != "shortlisted":
            return FILTERS[e["decision"]]
        if e.get("in_research") is False:
            return "Nicht vorgelegt · Recherchebudget"
        d = decisions.get(e["candidate_id"])
        if not d:
            return "Offen"
        if d["code"] != "selected":
            return REASONS[d["code"]] + (" · " + clean(d["reason"]) if d.get("reason") else "")
        key = d["story_id"]
        if key not in picks:
            return "Nach Recherche ausgesondert · " + clean(d.get("screened_out", "Zuordnung fehlt"))
        if complete and key not in approved:
            return "Im Entwurf entfallen"
        return ("Freigegeben" if complete else "Ausgewählt") + " · " + clean(picks[key]["why"])

    lines.extend(["", "## Verpasste Chancen", "",
                  f"Ab {HIGH_SCORE} Rohpunkten vor Quellenabzug. Mehrfachmeldungen zählen hier nur einmal."])
    high = sorted((e for e in entries if e["score"] >= HIGH_SCORE), key=lambda e: -e["score"])
    groups = {}
    if reviewed:
        groups["Redaktionell abgelehnt oder entfallen"] = [
            e for e in high if e["candidate_id"] in decisions
            and decisions[e["candidate_id"]].get("story_id") not in (approved if complete else picks)]
    groups["Durch ein Limit ausgeschlossen"] = [
        e for e in high if e.get("in_research") is False or e["decision"] in ("source limit", "shortlist limit")]
    for heading, group in groups.items():
        lines.extend(["", f"### {heading} ({len(group)})", ""])
        for e in group:
            lines.append(f"- {e['candidate_id']} · {e['score']} · {clean(e['source'])} · {clean(e['title'])} — {outcome(e)}")

    examples = metadata.get("reader_examples", {})
    narrow = [e for e in entries if e.get("limited_scope")]
    lines.extend(["", "## Nachrichtenwert und Leserfeedback", "",
                  "Die Beispiele dienen der Recherche als Orientierung. Sie verändern die Punktzahl nicht.", ""])
    for rating, label in (("more", "Mehr davon"), ("less", "Weniger davon")):
        for example in examples.get(rating, []):
            lines.append(f"- {label} · {clean(example['title'])} — {clean(example['reason'])}")
    if not examples:
        lines.append("Keine Beispiele hinterlegt.")
    lines.extend(["", f"### Nachrangige Anleitungen und Spezialfälle ({len(narrow)})", ""])
    for e in narrow:
        lines.append(f"- {e['candidate_id']} · {e['score']} · {clean(e['title'])} "
                     f"({clean(e['limited_scope'])}) — {outcome(e)}")

    lines.extend(["", "## Rangliste der Vorauswahl", "",
                  "Die Reihenfolge berücksichtigt reservierte Plätze und nachrangige Themen. "
                  "Die Punkte zeigen den Rohwert und den Wert nach dem Quellenabzug.",
                  "Zuerst gehen Themen mit abgerufenem Text an Codex, danach entscheidet der Rang.", "",
                  "| Rang | ID | Punkte | Quelle | Thema | Entscheidung und Grund |",
                  "|---:|---|---:|---|---|---|"])
    for e in ranked:
        lines.append(f"| {e['rank']} | {e['candidate_id']} | {e['score']} → {e['ranking_score']} "
                     f"| {clean(e['source'])} | {clean(e['title'])} | {outcome(e)} |")
    if reviewed:
        lines.extend(["", "## Von der Recherche zur Ausgabe", ""])
        for key, pick in picks.items():
            ids = [k for k, d in decisions.items() if d.get("story_id") == key]
            final = approved.get(key)
            lines.append(f"- {', '.join(ids) or 'Ohne Feed-Zuordnung'} · {clean(pick['title'])} — {clean(pick['why'])}")
            if pick.get("news_value") in newsletter.NEWS_VALUES:
                lines.append(f"  - {newsletter.NEWS_VALUES[pick['news_value']]} · {clean(pick['changed'])}")
            if complete:
                lines.append("  - " + (clean(final["title"]) if final else "Im Entwurf entfallen"))
            lines.extend("  - " + clean(url) for url in (final or pick)["urls"])
    lines.extend(["", *source_table(output, run_date, stats, reviewed, complete),
                  "", "## Einzelbewertungen", "",
                  "Maximal 100 Punkte aus Relevanz (25), Neuigkeit (30), Überraschung (20), "
                  "Praxisnutzen (10) und Auswirkung (15).", ""])
    if "publisher_penalty" in metadata:
        lines.extend([f"Pro früherem Beitrag desselben Herausgebers werden {metadata['publisher_penalty']} Punkte "
                      f"abgezogen. Das Limit liegt bei {metadata['limits']['max_per_source']} Beiträgen.", ""])
    for e in ranked:
        lines.extend(details(e))
    save(output / "selection.md", "\n".join(lines))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Re-run local ranking on a saved feed snapshot.")
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    _, log = shortlist(json.loads(args.snapshot.read_text(encoding="utf-8")))
    print(json.dumps(log, ensure_ascii=False, indent=2))
