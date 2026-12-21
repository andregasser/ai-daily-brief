"""Persist reviewed evidence with stable IDs, retaining existing history."""
from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path

try:
    from .prepare_daily_context import canonical_url
except ImportError:
    from prepare_daily_context import canonical_url


OUTCOMES = {"confirmed", "falsified", "progress"}


def scorecard(items):
    counts = Counter(item["status"] for item in items)
    return {key: counts[key] for key in ("confirmed", "falsified", "expired", "open", "progress")}


def prediction_review_pairs(audit, candidates, *, require_all=True):
    """Reject incomplete handoffs before spending tokens on the draft."""
    eligible = {item["id"]: item for item in candidates}
    pairs = []
    seen = set()
    for review in audit.get("continuity_reviews", []):
        if review.get("kind") != "prediction":
            continue
        key = review.get("id")
        if key in seen or key not in eligible:
            raise ValueError("Unknown or duplicate prediction review")
        seen.add(key)
        item = eligible[key]
        if not isinstance(review.get("assessment"), str) or not review["assessment"].strip():
            raise ValueError(f"Missing prediction assessment for {key}")
        pairs.append((item, review))
    if require_all and seen != set(eligible):
        raise ValueError("Missing review for a supplied prediction")
    return pairs


def validate_prediction_reviews(audit, candidates, date, *, replay=False):
    """Only independently checked, retrieved evidence may change a due forecast."""
    report = audit.get("red_team_report", {})
    checks = report.get("source_checks", []) + audit.get("initial_review_source_checks", [])
    checked = {canonical_url(c["url"]) for c in checks if c.get("excerpt", "").strip()}
    verified = set()
    for page in audit.get("retrieval", []):
        if page.get("status") == "ok":
            aliases = {canonical_url(page["url"]), canonical_url(page.get("final_url") or page["url"])}
            if aliases & checked:
                verified.update(aliases)
    for item, review in prediction_review_pairs(audit, candidates, require_all=not replay):
        key = item["id"]
        repeated = replay and observation(review, date) in item.get("reviews", [])
        if item.get("status") not in {"open", "progress"} and not repeated:
            raise ValueError(f"Prediction already closed for {key}")
        if not review.get("outcome"):
            continue
        if (report.get("approved") is not True or report.get("issues") != []
                or review["outcome"] not in OUTCOMES
                or not item.get("review_after") or item["review_after"] > date
                or not item.get("confirmation_criteria") or not item.get("falsification_criteria")):
            raise ValueError(f"Invalid or premature prediction outcome for {key}")
        sources = review.get("sources", [])
        if not isinstance(sources, list) or not sources or any(
                not isinstance(s, dict) or not isinstance(s.get("url"), str)
                or not s["url"].startswith(("https://", "http://"))
                or canonical_url(s["url"]) not in verified for s in sources):
            raise ValueError(f"Prediction outcome needs retrieved and independently checked evidence for {key}")
        summary = review.get("summary")
        if not isinstance(summary, dict) or not all(isinstance(summary.get(lang), str) and summary[lang].strip()
                                                   for lang in ("de", "en")):
            raise ValueError(f"Prediction outcome needs a bilingual summary for {key}")


def save(path, doc):
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n")


def append_record(records, record):
    existing = next((x for x in records if x.get("id") == record["id"]), None)
    if existing is None:
        records.append(record)
    elif existing != record:
        raise ValueError("Refusing to overwrite a different historical record: " + record["id"])


def observation(review, date):
    entry = {"date": date, "note": review["assessment"], "sources": review.get("sources", [])}
    if review["kind"] == "prediction" and review.get("outcome"):
        entry.update(outcome=review["outcome"], summary=review.get("summary"))
    return entry


def record_observation(item, review, date):
    entry = observation(review, date)
    history = item.setdefault("reviews", [])
    if entry in history:
        return
    if "outcome" in entry:
        item["status"] = entry["outcome"]
    history.append(entry)
    item["last_reviewed"] = date


def prepare_predictions(brief, root):
    """Build the scorecard before rendering, without writing any files."""
    date, audit = brief["date"], brief["research_audit"]
    doc = json.loads((root / "data/predictions.json").read_text())
    records = doc["predictions"]
    reviews = [r for r in audit.get("continuity_reviews", []) if r.get("kind") == "prediction"]
    by_id = {item["id"]: item for item in records}
    # Revalidate against the complete ledger, including exact replays of closed records.
    validate_prediction_reviews(audit, records, date, replay=True)
    for review in reviews:
        record_observation(by_id[review["id"]], review, date)
    for prediction in brief["predictions"]:
        identifier = "pred-" + date + "-" + hashlib.sha256(prediction["prediction"].encode()).hexdigest()[:12]
        append_record(records, {**prediction, "id": identifier, "created": date, "status": "open", "evidence": []})
    doc["updated_at"] = date
    doc["scorecard"] = scorecard(records)
    if reviews:
        doc["last_daily_review"] = date
        doc["last_daily_review_note"] = f"Reviewed {len(reviews)} forecasts. Missing evidence leaves status unchanged."
    return doc


def update(brief, root: Path, predictions=None):
    if predictions is None:
        predictions = prepare_predictions(brief, root)
    date = brief["date"]
    audit = brief["research_audit"]
    claims_path = root / "data/claims.json"
    claims = json.loads(claims_path.read_text())
    for claim in audit["claims"]:
        # The date and content determine the ID; a model cannot replace old claims.
        identifier = date + "-" + hashlib.sha256(claim["claim"].encode()).hexdigest()[:12]
        append_record(claims["claims"], {**claim, "id": identifier, "date": date})
    claims["updated_at"] = date
    save(claims_path, claims)

    save(root / "data/predictions.json", predictions)

    targets = {"builder": ("builder_radar", "items"), "thesis": ("theses", "theses"),
               "storyline": ("storylines", "storylines"), "trend": ("trends", "topics")}
    for review in audit.get("continuity_reviews", []):
        if review.get("kind") == "prediction":
            continue
        if review.get("kind") not in targets:
            raise ValueError("Unknown continuity kind")
        filename, key = targets[review["kind"]]
        path = root / f"data/{filename}.json"
        doc = json.loads(path.read_text())
        item = next((x for x in doc[key] if x.get("id") == review.get("id")), None)
        if item is None:
            raise ValueError("Review references an unknown memory ID")
        record_observation(item, review, date)
        save(path, doc)

    metrics_path = root / "data/source_metrics.json"
    metrics = json.loads(metrics_path.read_text())
    # Idempotent observation counters based on actual collector measurements.
    runs = metrics.setdefault("pipeline_observations", {})
    if date not in runs:
        observations = audit.get("source_coverage", {}).get("observations", [])
        for observation in observations:
            record = metrics["sources"].setdefault(observation["source"], {"counters": {}, "observation_days": 0})
            if observation["status"] == "ok":
                counters = record.setdefault("counters", {})
                counters["items_seen"] = counters.get("items_seen", 0) + observation["items_seen"]
                record["observation_days"] = record.get("observation_days", 0) + 1
                record["last_observed"] = date
        runs[date] = observations
    metrics["last_updated"] = date
    save(metrics_path, metrics)
