"""Keep only counters from codex exec --json. Never persist raw CLI events."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

COUNTERS = ("input_tokens", "cached_input_tokens", "output_tokens",
            "reasoning_output_tokens", "cache_write_input_tokens", "total_tokens")


def totals(rows):
    """Sum reported values only. Missing data is distinct from a reported zero."""
    summary = {}
    for key in COUNTERS:
        values = [row[key] for row in rows if row.get(key) is not None]
        summary[key] = sum(values) if values else None
    summary["web_searches"] = sum(row["web_searches"] for row in rows)
    summary["complete"] = bool(rows) and all(row["complete"] for row in rows)
    return summary


def read_usage(stream, *, interrupted=False):
    turns = []
    searches = started = 0
    incomplete = interrupted
    for line in (stream or "").splitlines():
        try:
            event = json.loads(line)
        except (ValueError, RecursionError):
            incomplete = True
            continue
        if not isinstance(event, dict):
            continue
        kind = event.get("type")
        if kind == "turn.started":
            started += 1
        elif kind == "turn.failed":
            incomplete = True
        elif kind == "item.completed":
            item = event.get("item")
            if isinstance(item, dict) and item.get("type") == "web_search":
                searches += 1
        elif kind == "turn.completed":
            usage = event.get("usage")
            if not isinstance(usage, dict):
                incomplete = True
                continue
            row = {k: usage[k] for k in COUNTERS[:-1]
                   if type(usage.get(k)) is int and usage[k] >= 0}
            if "input_tokens" not in row or "output_tokens" not in row:
                incomplete = True
                continue
            row["total_tokens"] = row["input_tokens"] + row["output_tokens"]
            turns.append(dict(row, web_searches=0, complete=True))
    result = totals(turns)
    result["web_searches"] = searches
    result["complete"] = bool(turns) and not incomplete and started <= len(turns)
    return result


def format_usage(row):
    def number(key):
        return f"{row[key]:,}" if row[key] is not None else "?"
    suffix = "" if row["complete"] else " [incomplete]"
    return (f"{number('total_tokens')} tokens | input {number('input_tokens')} "
            f"(cached {number('cached_input_tokens')}) | output {number('output_tokens')} "
            f"(reasoning {number('reasoning_output_tokens')}) | web {row['web_searches']}{suffix}")


def save(path, document):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(document, indent=2) + "\n")
    tmp.replace(path)


class Monitor:
    """The daily runner holds daily.lock across all updates to the date file."""

    def __init__(self, output, run_date, metrics_dir=None):
        self.local = output / "diagnostics" / "token-usage.json"
        self.daily = Path(metrics_dir) / f"{run_date}.json" if metrics_dir else None
        self.run_id = output.resolve().parent.name
        self.run = {"started_at": datetime.now(timezone.utc).isoformat(),
                    "generation_status": "running", "stages": []}
        self.date = run_date

    def start(self, stage):
        # An outer process timeout can kill the generator before its finally block.
        self.run["stages"].append(dict(stage=stage, status="running", elapsed_seconds=None,
                                       **read_usage(None)))
        self.persist()

    def record(self, stage):
        stages = self.run["stages"]
        if stages and stages[-1].get("status") == "running":
            stages[-1] = stage
        else:
            stages.append(stage)
        self.persist()

    def finish(self, status):
        self.run["generation_status"] = status
        self.persist()
        print("Codex run: " + format_usage(self.run["totals"]), flush=True)

    def persist(self):
        self.run["totals"] = totals(self.run["stages"])
        try:
            save(self.local, self.run)
            if self.daily:
                day = (json.loads(self.daily.read_text()) if self.daily.exists()
                       else {"date": self.date, "runs": {}})
                day["runs"][self.run_id] = self.run
                day["totals"] = totals([run["totals"] for run in day["runs"].values()])
                save(self.daily, day)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            print(f"Token report could not be saved ({type(exc).__name__})", file=sys.stderr)
