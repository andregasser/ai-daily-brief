"""Common rules for the bilingual newsletter draft and its rendered fragments."""
import re
from urllib.parse import urlsplit

# Reading order and upper limits. Sparse editions can omit any section.
SECTIONS = {
    "news": (5, "🚀 News & Releases", "🚀 News & Releases"),
    "security": (4, "🛡️ AI Security", "🛡️ AI Security"),
    "tools": (4, "🛠️ Tools & Open Source", "🛠️ Tools & Open Source"),
    "engineering": (3, "⚙️ Engineering & Praxis", "⚙️ Engineering in practice"),
    "research": (2, "🔬 Forschung verständlich erklärt", "🔬 Research explained"),
    "reads": (2, "💡 Lesenswert & Überraschendes", "💡 Worth reading"),
    "quick": (5, "⚡ Quick Links", "⚡ Quick Links"),
}


SECURITY_LABELS = {
    "vulnerability": {"de": "Schwachstelle", "en": "Vulnerability"},
    "attack": {"de": "Beobachteter Angriff", "en": "Observed attack"},
    "leak": {"de": "Datenleck", "en": "Data leak"},
    "defense": {"de": "Schutzmassnahme", "en": "Mitigation"},
    "lab": {"de": "Laborbefund", "en": "Lab finding"},
}
ADVISORY_ID = re.compile(r"\b(?:CVE-\d{4}-\d{4,}|GHSA-[a-z0-9]{4}(?:-[a-z0-9]{4}){2})\b", re.I)


def advisory_ids(text):
    return {identifier.upper() for identifier in ADVISORY_ID.findall(text)}


def story_advisories(story, lang):
    return advisory_ids(" ".join([story["title"][lang], *story["body"][lang]]))


def validate_security(story, claims):
    if story["security_type"] in {"attack", "leak"} and story["evidence"] == "early_signal":
        raise ValueError("Preliminary evidence cannot establish a real attack or data leak")
    links = {s["url"] for s in story["sources"]}
    if not any(s["url"] in links for claim in claims for s in claim["support"]):
        raise ValueError("AI Security needs claim-level support linked to the story")
    if story_advisories(story, "de") != story_advisories(story, "en"):
        raise ValueError("AI Security advisory identifiers must match in both languages")


def check_order(counts):
    kinds = [kind for kind, _ in counts]
    if kinds != [kind for kind in SECTIONS if kind in kinds]:
        raise ValueError("Use each section once in " + ", ".join(SECTIONS) + " order")
    for kind, count in counts:
        if not 1 <= count <= SECTIONS[kind][0]:
            raise ValueError(f"Expected 1–{SECTIONS[kind][0]} stories in {kind}")
    if not 4 <= sum(count for _, count in counts) <= 16:
        raise ValueError("Expected 4–16 verified stories")


def validate_activity(brief):
    activity = brief["try_today"]
    story_urls = {s["url"] for section in brief["sections"] for story in section["stories"]
                  for s in story["sources"]}
    primary = {s["url"] for claim in brief["research_audit"]["claims"] for s in claim["support"]
               if s["role"] == "primary" or s["role"].startswith("primary_")}
    urls = {s["url"] for s in activity["sources"]}
    if not urls.intersection(story_urls) or not urls <= primary:
        raise ValueError("try_today requires primary claim support and a source shared with a news item")
    for source in activity["sources"]:
        link = urlsplit(source["url"])
        if not source["label"].strip() or link.scheme not in {"http", "https"} or not link.hostname:
            raise ValueError("try_today needs a labelled HTTP(S) link to the original instructions")
    for lang in ("de", "en"):
        parts = [activity[key][lang].strip() for key in ("title", "requires", "action", "result")]
        if len(set(parts)) != len(parts) or sum(len(v.split()) for v in parts) > 80:
            raise ValueError(f"try_today needs distinct steps within 80 words in {lang}")


def validate(brief):
    check_order([(s["kind"], len(s["stories"])) for s in brief["sections"]])
    if "try_today" in brief:
        validate_activity(brief)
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
                if len(title.split()) > 16:
                    issues.append(f"{path}.title.{lang} needs a concrete headline in at most 16 words")
                titles.add(title)
                body = story["body"][lang]
                text = " ".join(" ".join(body).casefold().split())
                if len(body) != 1 or not text or len(text.split()) > limit:
                    issues.append(f"{path}.body.{lang} needs one paragraph of at most {limit} words")
                if text in paragraphs:
                    issues.append(f"{path} repeats an entire {lang} paragraph")
                paragraphs.add(text)
                if lang == "de":
                    if section["kind"] == "security":
                        validate_security(story, brief["research_audit"]["claims"])
                    for source in story["sources"]:
                        url = urlsplit(source["url"])
                        if url.scheme not in {"http", "https"} or not url.hostname:
                            issues.append(f"{path} needs a direct HTTP(S) article link")
    if issues:
        raise ValueError(". ".join(issues))
