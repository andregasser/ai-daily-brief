"""Select practical lessons from the full library, independently of the news ranking."""
import json
import re
import unicodedata


def normalized(value):
    words = re.findall(r"\w+", unicodedata.normalize("NFKC", value).casefold().replace("_", " "))
    for prefix in ("concept of the day", "konzept des tages", "what is", "what are", "was ist", "was sind"):
        parts = prefix.split()
        if words[:len(parts)] == parts:
            words = words[len(parts):]
    return " ".join(words)


def library(root):
    return json.loads((root / "data/concepts.json").read_text())["concepts"]


def keys(entry):
    values = [entry["id"], *entry.get("title", {}).values(), entry.get("name", ""),
              *(entry.get("aliases") or [])]
    return {normalized(v) for v in values if v}


def shortlist(root):
    """Rotate subject areas, following the catalogue order within each area."""
    groups = json.loads((root / "config/concept_catalog.json").read_text())
    records = library(root)
    used = {key for entry in records for key in keys(entry)}
    last_seen = {}
    for entry in records:
        area = entry.get("area")
        last_seen[area] = max(last_seen.get(area, ""), entry.get("last_seen") or entry.get("first_seen") or "")
    options = []
    areas = sorted(groups, key=lambda area: last_seen.get(area, ""))
    for area in areas:
        group = groups[area]
        fresh = [topic for topic in group["topics"] if not used.intersection(keys(topic))]
        if fresh:
            options.append(dict(fresh[0], area=area, area_label=group["label"]))
    return options[:2], dict(area=areas[0], area_label=groups[areas[0]]["label"])


def assignment(options, fallback, pages):
    available = {p["url"] for p in pages if p["status"] == "ok" and p.get("text")}
    for topic in options:
        if topic["url"] in available:
            return topic
    # Exhaustion or two inaccessible references: require an original, sourced
    # practical lesson in the least recently covered area.
    return fallback


def validate(concept, records, date, plan=None):
    for lang in ("de", "en"):
        for field in ("title", "summary", "intuition", "example", "practical"):
            if not concept[field][lang].strip():
                raise ValueError(f"Empty concept.{field}.{lang}")
        paragraphs = concept["technical_depth"][lang]
        if not paragraphs or any(not text.strip() for text in paragraphs):
            raise ValueError(f"Explain how the concept works in {lang}")
    if plan and plan.get("id"):
        if concept["id"] != plan["id"]:
            raise ValueError(f"Use the assigned concept id {plan['id']}")
        if plan["url"] not in {s["url"] for s in concept["sources"]}:
            raise ValueError("Cite the supplied concept reference using its original URL")
    proposed = keys(concept)
    if plan and plan.get("id"):
        proposed.update(keys(plan))
    for entry in records:
        if entry["id"] == concept["id"] and entry.get("first_seen") == date and entry["title"] == concept["title"]:
            continue  # idempotent re-render of the same edition
        if proposed.intersection(keys(entry)):
            raise ValueError(f"Concept already covered: {entry['id']}. Choose a distinct practical topic.")


def metadata(plan, records):
    if not plan:
        return {}
    area = plan["area"]
    related = sorted((r for r in records if r.get("area") == area and r["id"] != plan.get("id")),
                     key=lambda r: r["first_seen"], reverse=True)
    return {"area": area, "area_label": plan["area_label"],
            "related_concepts": [r["id"] for r in related[:2]]}
