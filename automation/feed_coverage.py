"""Feed measurements belong to the collector, independently of article retrieval."""
from collections import Counter
import json


def measure(snapshot):
    """Derive the audit from the persisted feed results, including empty feeds."""
    feeds = snapshot["feeds"]
    sources = snapshot["sources"]
    configured = [(s["name"], s["feed"]) for s in sources if s.get("feed")]
    if configured != [(f["source"], f["url"]) for f in feeds]:
        raise ValueError("Feed results do not match the configured feeds")
    # Older snapshots did not record per-feed item counts separately.
    counts = Counter(item["source"] for item in snapshot["items"])
    observations, failures = [], []
    for feed in feeds:
        source = feed["source"]
        row = dict(source=source, status=feed["status"], items_seen=feed.get("items_seen", counts[source]))
        if "link_error" in feed:
            row["link_error"] = feed["link_error"]
        observations.append(row)
        if feed["status"] == "error":
            failures.append(dict(source=source, feed=feed["url"], error=feed.get("error")))
    coverage = dict(catalog_sources=len(sources), feed_sources=len(feeds),
                    successful_feeds=sum(f["status"] == "ok" for f in feeds),
                    failed_feeds=failures, observations=observations)
    validate(coverage)
    return coverage


def validate(coverage):
    """Check saved measurements even when the local snapshot is unavailable."""
    if coverage == {}:  # Legacy editions without feed observations.
        return
    if not isinstance(coverage, dict):
        raise ValueError("Invalid feed coverage")
    rows = coverage.get("observations")
    failures = coverage.get("failed_feeds")
    if not isinstance(rows, list) or not isinstance(failures, list):
        raise ValueError("Missing feed observations or failure records")
    if any(not isinstance(row, dict) or not isinstance(row.get("source"), str) or not row["source"]
           for row in rows + failures):
        raise ValueError("Invalid feed source")
    names = set()
    failed = []
    for row in rows:
        name = row["source"]
        if name in names or row.get("status") not in ("ok", "error"):
            raise ValueError("Invalid or duplicate feed observation")
        names.add(name)
        if row["status"] == "error":
            failed.append(name)
    if (coverage.get("feed_sources") != len(rows)
            or coverage.get("successful_feeds") != len(rows) - len(failed)
            or sorted(failed) != sorted(f["source"] for f in failures)):
        raise ValueError("Feed counts or failures disagree with recorded observations")


def verify(coverage, output, run_date):
    """Compare a run or restored checkpoint with its original collection log."""
    validate(coverage)
    path = output / "feed-items.json"
    if path.exists():
        snapshot = json.loads(path.read_text(encoding="utf-8"))
        if snapshot["run_date"] != run_date or measure(snapshot) != coverage:
            raise ValueError("Feed coverage disagrees with the run's feed snapshot")


def summary(coverage):
    """Give editors the measured totals and failures, never the rows to recount."""
    result = {key: value for key, value in coverage.items() if key != "observations"}
    links = {row["source"]: row["link_error"] for row in coverage.get("observations", []) if "link_error" in row}
    if links:
        result["link_errors"] = links
    return result
