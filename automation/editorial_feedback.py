"""Keep local preferences across disposable runs and bound the research prompt."""
import json
import os
from pathlib import Path


EXAMPLE = Path(__file__).resolve().parents[1] / "config/feedback.example.json"
PER_RATING = 4


def load(output):
    path = Path(os.environ["BRIEF_FEEDBACK_FILE"]) if os.environ.get("BRIEF_FEEDBACK_FILE") else output / "feedback.json"
    try:
        if not path.exists():
            with path.open("x", encoding="utf-8") as file:
                file.write(EXAMPLE.read_text(encoding="utf-8"))
        rows = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(rows, list):
            raise ValueError("expected an array")
        groups = {"more": [], "less": []}
        for index, row in enumerate(rows, 1):
            if (not isinstance(row, dict) or row.get("rating") not in ("more", "less")
                    or not all(isinstance(row.get(k), str) and row[k].strip() for k in ("title", "reason"))):
                raise ValueError(f"invalid example {index}")
            groups[row["rating"]].append({"title": row["title"].strip()[:160], "reason": row["reason"].strip()[:200]})
        return {key: examples[-PER_RATING:] for key, examples in groups.items() if examples}
    except (OSError, ValueError) as error:
        print(f"Editorial feedback unavailable at {path} ({error}). Continuing without examples.", flush=True)
        return {}
