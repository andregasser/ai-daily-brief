"""Common rules for the bilingual newsletter draft and its rendered fragments."""
from urllib.parse import urlsplit

# Reading order and upper limits. Sparse editions can omit any section.
SECTIONS = {
    "news": (5, "🚀 News & Releases", "🚀 News & Releases"),
    "tools": (4, "🛠️ Tools & Open Source", "🛠️ Tools & Open Source"),
    "engineering": (3, "⚙️ Engineering & Praxis", "⚙️ Engineering in practice"),
    "research": (2, "🔬 Forschung verständlich erklärt", "🔬 Research explained"),
    "reads": (2, "💡 Lesenswert & Überraschendes", "💡 Worth reading"),
    "quick": (5, "⚡ Quick Links", "⚡ Quick Links"),
}


def check_order(counts):
    kinds = [kind for kind, _ in counts]
    if kinds != [kind for kind in SECTIONS if kind in kinds]:
        raise ValueError("Use each section once in news, tools, engineering, research, reads, quick order")
    for kind, count in counts:
        if not 1 <= count <= SECTIONS[kind][0]:
            raise ValueError(f"Expected 1–{SECTIONS[kind][0]} stories in {kind}")
    if not 4 <= sum(count for _, count in counts) <= 16:
        raise ValueError("Expected 4–16 verified stories")


def validate(brief):
    check_order([(s["kind"], len(s["stories"])) for s in brief["sections"]])
    issues = []
    for lang in ("de", "en"):
        topics = [part.strip().casefold() for part in brief["headline"][lang].split("·")]
        if len(topics) != 3 or not all(topics) or len(set(topics)) != 3:
            issues.append(f"headline.{lang} needs three distinct topics separated by ·")
        concept = brief["concept"]
        parts = [concept["intuition"][lang], *concept["technical_depth"][lang],
                 concept["example"][lang], concept["practical"][lang], concept.get("code", "")]
        words = sum(len(part.split()) for part in parts)
        if not 120 <= words <= 180:
            issues.append(f"concept.{lang} has {words} words, aim for 150 (120–180 excluding title and summary)")
        titles, paragraphs = set(), set()
        for i, section in enumerate(brief["sections"]):
            limit = 30 if section["kind"] == "quick" else 90
            for j, story in enumerate(section["stories"]):
                path = f"sections[{i}].stories[{j}]"
                title = " ".join(story["title"][lang].casefold().split()).rstrip(".!?")
                if not title or title in titles:
                    issues.append(f"{path}.title.{lang} needs a distinct news title")
                titles.add(title)
                body = story["body"][lang]
                text = " ".join(" ".join(body).casefold().split())
                if len(body) != 1 or not text or len(text.split()) > limit:
                    issues.append(f"{path}.body.{lang} needs one paragraph of at most {limit} words")
                if text in paragraphs:
                    issues.append(f"{path} repeats an entire {lang} paragraph")
                paragraphs.add(text)
                if lang == "de":
                    for source in story["sources"]:
                        url = urlsplit(source["url"])
                        if url.scheme not in {"http", "https"} or not url.hostname:
                            issues.append(f"{path} needs a direct HTTP(S) article link")
    if issues:
        raise ValueError(". ".join(issues))
