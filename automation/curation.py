"""Cheap, auditable discovery signals. Only the research editor decides what is news."""
from collections import Counter
import re
try:
    from .evidence_cache import host
except ImportError:
    from evidence_cache import host

AI = re.compile(r"\b(ai|ki|llms?|gpt\w*|chatgpt|claude|codex|gemini|copilot|deepseek|llama|ollama|"
                r"code review|pull requests?|review bot|openai|anthropic|hugging face|mistral|rag|mcp|transformers?|inference|künstliche\w* intelligenz|"
                r"smart glasses|kamerabrillen?|machine learning|language models?|sprachmodell\w*|agents?|agenten|generative|diffusion)\b")
PRACTICE = re.compile(r"\b(docker|self.host\w*|local\w*|lokal\w*|cli|sdk|api|git(hub)?|code review|"
                      r"open.source|deploy\w*|workflows?|automat\w*|plugins?|run|install\w*|how to|"
                      r"download|tools?|coding|debug\w*|tutorial|hands.on|try|guide)\b")
SURPRISE = re.compile(r"\b(first|unexpected|surpris\w*|instead|despite|fails?|without|ban\w*|court|"
                      r"trotz|verb(ot|ietet)\w*|erstmals|gericht|ohne|überrasch\w*|scheitert)\b")
IMPACT = re.compile(r"\b(cost\w*|preis\w*|pric\w*|cheaper|faster|kosten\w*|privacy|datenschutz|"
                    r"security|outage|ausfall|court|gericht|license|lizenz\w*|access|zugang|free|"
                    r"availability|verfügbar|shuts down|defaults?|deprecat\w*)\b|\d+\s*%")
ALIASES = {word: group for group, words in {
    "meta": "metas",
    "glasses": "glasses smartglasses kamerabrille kamerabrillen brille brillen",
    "ban": "ban bans banned verbot verboten verbietet verkaufsverbot verbieten",
    "netherlands": "dutch netherlands niederlande niederlanden niederländisches",
    "court": "court gericht", "search": "search websearch suche websuche",
    "personal": "personalized personalised personalisiert personalisierte",
    "release": "launch launches releases released veröffentlicht startet stellt",
}.items() for word in words.split()}
STOP = set("the and for with how from its new this that now und der die das mit auf für von den ein eine des aus bei vor geht".split())


def terms(title):
    text = title.casefold().replace("stop selling", "ban")
    return {ALIASES.get(w, w) for w in re.findall(r"\d+(?:\.\d+)+|\w+", text)
            if (len(w) >= 3 or w.isdigit()) and w not in STOP}


def same_event(a, b):
    common = len(a & b)
    # A product family alone does not equate two releases.
    def versions(keys):
        return {word for word in keys if any(c.isdigit() for c in word)}

    if versions(a) != versions(b):
        return False
    return bool(a) and (a == b or (common >= 3 and common >= 0.7 * min(len(a), len(b))))


def score(item, previous):
    title = item["title"].casefold()
    summary = item.get("summary", "").casefold()
    release = "/releases/tag/" in item["url"]
    if release:
        # Generated attestations and GitHub links do not describe the feature.
        summary = re.split(r"website:|assisted-by:|attestations:|signed-off-by:", summary)[0]
    text = title + " " + summary
    relevant = release or AI.search(text)
    useful = PRACTICE.search(text)
    topical = release or AI.search(title)
    proxy = host(item["url"]) == "news.google.com"
    routine = release and (len(summary) < 50 or "alpha" in title)
    # Each factor has a fixed point ceiling. A source's role is not a quality score.
    return {
        "relevance": 25 if topical and useful else 20 if topical else 14 if relevant else 5,
        "novelty": 0 if routine or any(same_event(terms(title), t) for t in previous)
                   else 20 if item.get("published_at") else 10,
        "practical": 20 if useful and topical and not routine else 10 if useful and relevant else 0,
        "surprise": 15 if SURPRISE.search(title) else 0,
        "impact": 10 if IMPACT.search(title) else 5 if IMPACT.search(text) else 0,
        "quality": 0 if proxy else {1: 10, 2: 7, 3: 4}.get(item.get("tier"), 2),
    }


def shortlist(items, headlines, limit, per_source):
    previous = [terms(topic) for title in headlines if title for topic in title.split("·")]
    log, ranked = [], []
    for item in items:
        points = score(item, previous)
        entry = dict(url=item["url"], title=item["title"], source=item["source"],
                     points=points, score=sum(points.values()))
        log.append(entry)
        ranked.append((entry, item))
    ranked.sort(key=lambda pair: (pair[0]["score"], pair[1].get("published_at") or ""), reverse=True)
    counts, groups, seen = Counter(), [], set()
    for entry, item in ranked:
        url, source = item["url"], item["source"]
        if url in seen:
            entry["decision"] = "duplicate URL"
            continue
        seen.add(url)
        if not host(url) or not url.startswith(("http://", "https://")):
            entry["decision"] = "invalid article URL"
            continue
        if entry["points"]["relevance"] == 5 and source in {
                "Product Hunt", "GitHub Trending", "heise online", "BBC Technology", "NYT Technology"}:
            entry["decision"] = "no clear AI connection"
            continue
        tokens = terms(item["title"])
        match = next((lead for keys, lead in groups if same_event(keys, tokens)), None)
        if match:
            entry.update(decision="same event", grouped_with=match["url"])
            if len(match.setdefault("also_reported", [])) < 3:
                match["also_reported"].append({"source": source, "url": url})
            continue
        # A single publisher may operate several subject feeds.
        publisher = "arXiv" if source.startswith("arXiv ") else source
        if counts[publisher] >= per_source:
            entry["decision"] = "source limit"
            continue
        entry["source_round"] = counts[publisher] + 1
        candidate = dict(item, score=entry["score"])
        groups.append((tokens, candidate))
        counts[publisher] += 1

    # Sample the strongest item from each publisher before taking second items.
    entries = {entry["url"]: entry for entry in log if "source_round" in entry}
    groups.sort(key=lambda pair: entries[pair[1]["url"]]["source_round"])
    for index, (_, item) in enumerate(groups):
        entries[item["url"]]["decision"] = "shortlisted" if index < limit else "shortlist limit"
    return [item for _, item in groups[:limit]], log
