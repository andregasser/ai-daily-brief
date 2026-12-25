#!/usr/bin/env python3
"""Restore completed, same-day research and optional draft; never approval."""
import argparse
import json
import os
from pathlib import Path
import shutil

try:
    from .update_intelligence import prediction_review_pairs
except ImportError:
    from update_intelligence import prediction_review_pairs

FILES = ("research-input.json", "editorial-context.json", "evidence.json", "research.json", "research.response.json")


def restore(source, output, run_date):
    try:
        files = list(FILES)
        files.extend(name for name in ("feed-items.json", "selection.json") if (source / name).is_file())
        phases = ['research']
        if (source / 'draft.json').exists() or (source / 'draft.response.json').exists():
            files += ['draft.json', 'draft.response.json']
            phases.append('draft')
        values = {name: json.loads((source / name).read_text()) for name in files}
        for name in ("research-input.json", "editorial-context.json"):
            if values[name]["run_date"] != run_date:
                return False
        if 'draft' in phases and values["draft.json"]["date"] != run_date:
            return False
        prediction_review_pairs(values["research.json"],
                                values["editorial-context.json"].get("predictions_due_or_near_due", []))
        for phase in phases:
            response = values[phase + ".response.json"]
            if response["status"] != "completed":
                return False
            text = "".join(part["text"] for item in response["output"] if item.get("type") == "message"
                           for part in item.get("content", []) if part.get("type") == "output_text")
            if json.loads(text) != values[phase + ".json"]:
                return False
    except (OSError, ValueError, KeyError, TypeError):
        return False
    output.mkdir(parents=True, exist_ok=True)
    for name in files:
        shutil.copyfile(source / name, output / name)
    (output / "checkpoint-restored.json").write_text(json.dumps({"date": run_date, "phases": phases}) + "\n")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run_date")
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", type=Path, default=Path(".ai-daily"))
    args = parser.parse_args()
    restored = restore(args.source, args.output, args.run_date)
    print("Restored completed editorial phases" if restored else "No reusable checkpoint")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as handle:
            handle.write(f"restored={str(restored).lower()}\n")
