"""Cheap, auditable discovery signals. Only the research editor decides what is news."""
from collections import Counter
import re
import urllib.parse

try:
    from . import artificial_analysis
    from .evidence_cache import host
except ImportError:
    import artificial_analysis
    from evidence_cache import host


def canonical_url(value: str) -> str:
    try:
        parsed = urllib.parse.urlsplit(value)
        query = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
        query = [(k, v) for k, v in query if not k.lower().startswith("utm_") and k.lower() not in {"ref", "source"}]
        return urllib.parse.urlunsplit((parsed.scheme.lower(), parsed.netloc.lower(), parsed.path.rstrip("/"), urllib.parse.urlencode(query), ""))
    except Exception:
        return value


AI = re.compile(r"\b(ai|ki|llms?|gpt\w*|chatgpt|claude|codex|gemini|copilot|deepseek|llama|ollama|"
                r"code review|pull requests?|review bot|openai|anthropic|hugging face|mistral|rag|mcp|transformers?|inference|künstliche\w* intelligenz|"
                r"vllm|grok|qwen|coding assistant|computer use|smart glasses|kamerabrillen?|machine learning|language models?|sprachmodell\w*|agents?|agenten|generative|diffusion)\b")
PRACTICE = re.compile(r"\b(docker|self.host\w*|local\w*|lokal\w*|cli|sdk|api|git(hub)?|code review|"
                      r"open.source|deploy\w*|workflows?|automat\w*|plugins?|run|install\w*|how to|"
                      r"download|tools?|coding|debug\w*|tutorial|hands.on|try|guide)\b")
# Topic clues are for discovery only. Require a specific change before rewarding
# superlatives. Compact local models often have no literal "AI" in their title.
LOCAL_MODEL = re.compile(r"\b(?:\d+(?:[.,]\d+)?[bm]\b.{0,60}\b(?:reasoning|parameters?|inference|v?ram|\d+(?:[.,]\d+)?\s*gb)|"
                         r"quantiz\w*|quantisier\w*|gguf|open.weights?|local (?:models?|llms?|ai)|lokale\w* (?:ki|modell\w*))\b")
CODING = re.compile(r"\b(?:codex|claude code|github copilot|coding.agents?|code.assistants?|"
                    r"coding.assistent\w*|agentic coding|cursor (?:ide|editor)|devin)\b")
CAPABILITY = re.compile(r"\b(?:releases?|unveils?|launch\w*|introduc\w*|new (?:models?|features?)|"
                        r"now (?:runs?|supports?|can)|veröffentlicht|stellt vor|neue\w* modelle?|kann jetzt)\b")
DEMO = re.compile(r"\b(?:demos?|prototyp\w*|experiments?|selbstversuch|show hn|computer use|"
                  r"(?:generat\w*|erzeug\w*|creates?) .{0,45}(?:3d|videos?|music|musik|animations?)|"
                  r"(?:from|aus) (?:source code|programmcode|a single (?:photo|image)))\b")
SURPRISE = re.compile(r"\b(?:unexpected\w*|surpris\w*|despite|fails?|refuses?|misbehav\w*|outperforms?|"
                      r"beats|bypasses|reverses|trotz|überrasch\w*|scheitert|übertrifft|umgeht|"
                      r"(?:open.source.)?alternative (?:to|zu\w*)|(?:\d+[.,]?\d*\s*[×x]|half the) (?:faster|cheaper|speed|cost|schneller|günstiger))\b")
INFRA = re.compile(r"\b(?:gpu[s]?|vram|inference|inferenz|ai chips?|ki.chips?|model.routing|"
                   r"modell.routing|datacenters?|data centers?|rechenzentr\w*|latency|latenz|benchmark\w*)\b")
NICHE = re.compile(r"\b(?:case study|internal workflow|in.house|for financial services|for legal teams|"
                   r"customer story|fallstudie|firmenintern\w*|für finanzteams|für rechtsabteilungen)\b")
TUTORIAL = re.compile(
    r"\b(?:how to|how (?:i|we) (?:use|call|connect|configure|integrate)|i never thought to|tutorial|"
    r"step.by.step|walkthrough|quickstart|getting started|integration guide|setup guide|"
    r"(?:connect|configure|integrate|set up) (?:your|an?)|einrichten|konfigurieren|"
    r"anleitung|schritt für schritt|einstieg in|so (?:richtest|verbindest|nutzt|geht)|"
    r"wie (?:ich|wir|man) .{0,60}(?:einrichte\w*|aufruf\w*|nutz\w*|verbind\w*))\b")
RESTRICTED = re.compile(
    r"\b(?:existing (?:customer|account|subscription)|customers only|enterprise (?:customers|account|plan)|"
    r"requires? (?:an? )?(?:paid|enterprise|api key)|bestandskunden|bestehende\w* (?:zugang|konto|abo)|"
    r"firmenzugang|unternehmenskonto|zugriffsschlüssel)\b")
DEVELOPMENT = re.compile(
    r"\b(?:new (?:open.source |ai )?(?:tool|agent|app|benchmark)|released?|announc\w*|"
    r"first (?:free|open.source)|erstmals (?:kostenlos|frei)|"
    r"discontinu\w*|shuts? down|deprecat\w*|acquires?|adopted|bans?|court|übernimmt|verbietet|"
    r"beschliesst|verabschiedet|neu\w* (?:ki.)?(?:tool|funktion|version)|jetzt verfügbar|"
    r"v?\d+\.\d+\.\d+)\b")
INCIDENT = re.compile(
    r"\b(?:cve-\d+|ghsa-|advisory|patched|patches|exploited|compromised|breached|leaked|"
    r"angriff auf|kompromittiert\w*|ausgenutzt|schliesst|schließt|sicherheitsupdate)\b")
RESULT = re.compile(
    r"(?:\d+(?:[.,]\d+)?\s*(?:%|[×x]\b|gb\b|gib\b|ms\b)|\b(?:benchmark results|postmortem|"
    r"measured|outperforms?|beats|bypasses|scheitert|übertrifft|umgeht|messwerte|testergebnisse)\b)")

IMPACT = re.compile(r"\b(cost\w*|spart|einspart|günstiger\w*|preis\w*|pric\w*|cheaper|faster|kosten\w*|privacy|datenschutz|"
                    r"security|outage|ausfall|court|gericht|license|lizenz\w*|access|zugang|free|"
                    r"acquisition|acquires?|merger|investment|funding round|legislation|regulations?|antitrust|"
                    r"übernahme|übernimmt|fusion|investition\w*|finanzierungsrunde|gesetz\w*|regulierung\w*|kartell\w*|"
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
STOP = set("the and for with how from its new this that now und der die das mit auf für von den ein eine des aus bei vor geht ist zur zum".split())


def terms(title):
    text = title.casefold().replace("stop selling", "ban")
    text = re.sub(r"\bv(?=\d+\.\d+)", "", text)
    return {ALIASES.get(w, w) for w in re.findall(r"\d+(?:\.\d+)+|\w+", text)
            if (len(w) >= 3 or w.isdigit()) and w not in STOP}


def same_event(a, b):
    common = len(a & b)
    if common < 3 and a != b:
        return False
    # A product family alone does not equate two releases.
    def versions(keys):
        return {word for word in keys if any(c.isdigit() for c in word)}

    if versions(a) != versions(b):
        return False
    return bool(a) and (a == b or (common >= 3 and common >= 0.7 * min(len(a), len(b))))


FIELD_REPORT = re.compile(
    r"\b(how (?:we|i|\w+ (?:built|uses?|runs?))|what we learned|lessons? (?:from|learned)|"
    r"postmortem|in production|case study|i (?:built|tried|tested)|our experience|"
    r"wie (?:wir|ich)|erfahrungsbericht|selbstversuch|praxistest|im produktivbetrieb)\b")
TOOL = re.compile(r"\b(self.host\w*|open.source|docker|local (?:model|llm|ai)|lokale\w* (?:ki|modelle?)|"
                  r"cli|mcp server|plugin|extensions?|download|install(?:ing)?)\b")
WORKFLOW = re.compile(r"\b(workflows?|automate[ds]?|automation|automatisier\w*|how to (?:build|run|use|test|deploy)|tutorial|step.by.step|walkthrough|anleitung|schritt für schritt)\b")
MATERIAL = re.compile(r"\b(security|vulnerabilit\w*|cve|breaking|data loss|outage|privacy|"
                      r"security fix|sicherheits\w*|datenverlust|migration|deprecat\w*|\d+x faster|adds? support|introduc\w*|new feature)\b")
MINOR = re.compile(r"\b(fix(?:es|ed)?|bugfix\w*|typo|bump|chore|patch release|minor|maintenance|alpha|"
                   r"more reliable|improved|behebt|fehlerkorrektur)\b")
CORPORATE = re.compile(r"\b(new research team|new (?:ceo|cto)|appoints|joins the board|"
                       r"neues forschungsteam|personalie|ernennt)\b")


# Feed hints only. "Agent", code review or security alone occur in unrelated IT stories.
SECURITY_AI = re.compile(
    r"\b(ai|ki|artificial intelligence|künstliche\w* intelligenz|llms?|language models?|sprachmodell\w*|"
    r"gpt\w*|chatgpt|openai|anthropic|claude|codex|gemini|copilot|deepseek|ollama|llama|vllm|mistral|"
    r"hugging face|langchain|open webui|cursor (?:ide|editor)|model context protocol|mcp|coding agents?|bedrock agentcore|"
    r"ki.assistent\w*|ki.agent\w*|chatbots?|machine learning|deepfakes?|prompt.injection\w*|model poisoning|jailbreaks?)\b")
SECURITY_EVENT = re.compile(
    r"\b(cve-\d{4}-\d+|ghsa-[\w-]+|vulnerabilit\w*|flaws?|zero.day|security (?:advisor(?:y|ies)|fix\w*|patch\w*|updates?)|"
    r"exploit\w*|malicious|malware|(?:cyber)?attacks?|attackers?|rce|remote code execution|backdoors?|breach\w*|hack(?:s|ed|ers?|ing)?|compromis\w*|"
    r"leak\w*|expos(?:e[ds]?|ure)|exfiltrat\w*|stolen|phishing|ransomware|unauthori[sz]ed|"
    r"prompt.injection\w*|poisoning|jailbreaks?|sandbox escape|guardrails?|mitigat\w*|hardening|"
    r"gegenmassnahmen|schutzmassnahmen|absicher\w*|sicherheits(?:lücke|update|vorfall|warnung)\w*|"
    r"schwachstell\w*|(?:cyber)?angriff\w*|angreifer\w*|daten(?:leck|abfluss|panne)\w*|gehackt|gestohlen|"
    r"kompromittiert\w*|ausgenutzt|schadsoftware|schadcode|unbefugt\w*)\b")
SECURITY_GUIDANCE = re.compile(
    r"\b(ai security|ki.sicherheit|security (?:of|for) (?:ai|llm)|securing|safeguard\w*|"
    r"protecting|defending|defen[cs]es?|protection|bedrohung\w*|schutz vor)\b")


def security_signal(text):
    return bool(SECURITY_AI.search(text) and (SECURITY_EVENT.search(text) or SECURITY_GUIDANCE.search(text)))


def security_event(item):
    """Prioritise concrete incident and patch leads over general guides for verification."""
    return item.get("discovery") == "security" and bool(SECURITY_EVENT.search(
        (item.get("title", "") + " " + item.get("summary", "")).casefold()))


# Order and minimum score for one priority page per discovery type.
DISCOVERY_MINIMUM = {
    "tool": 50, "coding": 50, "local model": 50,
    "experiment": 50, "workflow": 50, "field report": 60,
}


def signals(item):
    title = item["title"].casefold()
    summary = item.get("summary", "").casefold()
    release = "/releases/tag/" in item["url"]
    if release:
        summary = re.split(r"website:|assisted-by:|attestations:|signed-off-by:", summary)[0]
    text = title + " " + summary
    # A bug credited to a chatbot alone does not establish an AI incident.
    text = re.sub(r"\b(?:spotted|found|discovered) by (?:claude|chatgpt|codex)\b", "", text)
    paper = host(item["url"]) == "arxiv.org" or item.get("source") == "HF Daily Papers"
    if paper:
        # "Exploit" is often a mathematical verb in abstracts.
        text = re.sub(r"\b(?:to|we) exploit\b", "", text)
    if security_signal(text):
        return "security"
    if item.get("benchmark_kind"):
        return "benchmark"
    if not MATERIAL.search(text):
        if release and (len(summary.strip()) < 50 or MINOR.search(text)):
            return "maintenance"
        if CORPORATE.search(text):
            return "announcement"
    # A technique mentioned in an abstract is not necessarily available to try.
    if paper:
        return ""
    if LOCAL_MODEL.search(text):
        return "local model"
    if release or AI.search(text) or CODING.search(text):
        if DEMO.search(title) or (SURPRISE.search(title) and re.search(r"\b(?:agents?|agenten|model|modell)\b", title)):
            return "experiment"
        builder = "builder_radar" in item.get("roles", [])
        if FIELD_REPORT.search(text) or (builder and re.search(
                r"\b(we (?:built|use|ran|tried)|our (?:agent|team|system)|in.house|customers|self.improving)\b", text)):
            return "field report"
        if CODING.search(title) and (WORKFLOW.search(text) or re.match(r"(how|wie) ", title)):
            return "coding"
        if WORKFLOW.search(text):
            return "workflow"
        if item.get("source") == "GitHub Trending":
            return "tool"
        if TOOL.search(text) and (builder or re.search(
                r"\b(tool\w*|run|install|docker|self.host\w*|cli|download|app|library|server)\b", text)):
            return "tool"
    return ""


def score(item, previous=(), *, signal=None, covered=False, trace=None):
    title = item["title"].casefold()
    text = title + " " + item.get("summary", "").casefold()
    if signal is None:
        signal = signals(item)
    routine = signal in {"maintenance", "announcement"}
    hands_on = signal in {"tool", "workflow", "local model"}
    topical = bool(AI.search(title) or CODING.search(title) or signal or "/releases/tag/" in item["url"])
    relevant = bool(topical or AI.search(text) or INFRA.search(text))
    # Rate transferable skills above a single sector or internal rollout.
    # A recently posted recipe can describe a capability that has existed for years.
    result = RESULT.search(title)
    change = CAPABILITY.search(title) or DEVELOPMENT.search(title)
    tutorial = TUTORIAL.search(title) or RESTRICTED.search(text)
    specialist = NICHE.search(title)
    narrow = (signal not in {"security", "benchmark"} and not result
              and (specialist or (tutorial and not change)))
    niche = narrow or (signal == "field report" and not CODING.search(title) and not result)
    research = host(item["url"]) == "arxiv.org" or item.get("source") == "HF Daily Papers"
    if signal == "security":
        relevance = 25 if SECURITY_AI.search(title) or "primary" in item.get("roles", []) else 15
        relevance_rule = "KI-Sicherheit"
    elif routine or niche:
        relevance, relevance_rule = 10, "Routine" if routine else "Spezialfall"
    elif not relevant:
        relevance, relevance_rule = 5, "kein klares KI-Signal"
    elif research:
        relevance, relevance_rule = 15, "Forschungsarbeit"
    elif hands_on or signal == "experiment" or CODING.search(title) or (topical and CAPABILITY.search(title)):
        relevance, relevance_rule = 25, "Schwerpunktthema"
    elif topical or INFRA.search(text):
        relevance, relevance_rule = 20, "KI oder Infrastruktur"
    else:
        relevance, relevance_rule = 14, "KI im Kurztext"

    covered = covered or any(same_event(terms(title), t) for t in previous)
    active = relevant and not routine
    practical = hands_on or signal == "field report" or bool(CODING.search(title))
    unexpected = (SURPRISE.search(title) or (not research and DEMO.search(title)) or
                  (signal == "local model" and re.search(r"\d+\s*gb\b", title)) or
                  (practical and re.search(r"\b(?:first|erstmals)\b", title)))
    impact = signal == "security" or IMPACT.search(title)
    event = result or change or (signal == "security" and INCIDENT.search(text))
    if not event and signal == "experiment":
        event = DEMO.search(title)
    if covered or routine or narrow:
        novelty = 0
        rule = "bereits behandelt" if covered else "Routine" if routine else "Anleitung oder Spezialfall"
    elif event or signal == "benchmark":
        novelty = 30 if item.get("published_at") else 15
        clue = event[0] if isinstance(event, re.Match) else signal
        rule = f"{clue}, " + ("mit Datum" if novelty == 30 else "Datum ungeklärt")
    else:
        novelty = 10 if item.get("published_at") else 0
        rule = "nur Publikationsdatum" if novelty else "kein erkennbares Ereignis oder Datum"
    points = {
        "relevance": relevance,
        "novelty": novelty,
        "surprise": 20 if unexpected else 10 if SURPRISE.search(text) else 0,
        "practical": 10 if practical else 5 if PRACTICE.search(text) else 0,
        "impact": 15 if impact else 7 if IMPACT.search(text) else 0,
    }
    if not active:
        points.update(surprise=0, practical=0, impact=0)
    if trace is not None:
        trace["rules"] = {"relevance": relevance_rule, "novelty": rule}
        if narrow:
            trace["limited_scope"] = (specialist or tutorial)[0]
        for field, pattern in (("surprise", SURPRISE), ("practical", PRACTICE), ("impact", IMPACT)):
            if not active:
                trace["rules"][field] = "Routine" if routine else "kein KI-Bezug"
            elif points[field]:
                direct = {"surprise": unexpected, "practical": practical, "impact": impact}[field]
                clue = direct or pattern.search(text)
                if field == "practical" and practical and not (hands_on or signal == "field report"):
                    clue = CODING.search(title)
                trace["rules"][field] = clue[0] if isinstance(clue, re.Match) else signal
        trace["matches"] = {name: match[0] for name, pattern in (
            ("AI", AI), ("coding", CODING), ("local", LOCAL_MODEL), ("capability", CAPABILITY),
            ("niche", NICHE), ("security", SECURITY_EVENT), ("infra", INFRA), ("demo", DEMO),
            ("workflow", WORKFLOW), ("tool", TOOL), ("field report", FIELD_REPORT))
            if (match := pattern.search(text))}
    return points


PUBLISHER_PENALTY = 4


def ranking_score(points, earlier):
    """Soft diversity preference, also used when choosing which pages to fetch."""
    return points - PUBLISHER_PENALTY * earlier


def story_record(kind, story, claims, candidates):
    """Keep coverage in the existing daily audit, after the final editorial repair."""
    urls = [s["url"] for s in story["sources"]]
    keys = {canonical_url(url) for url in urls}
    related = [c for c in claims if any(canonical_url(s["url"]) in keys for s in c["support"])]
    entities = sorted({name for c in related for name in c.get("entities", [])})
    text = story["body"]["en"][0]
    originals = [c["title"] for c in candidates if canonical_url(c["url"]) in keys and c.get("title")]
    names = " ".join([*story["title"].values(), *originals, *entities])
    versions = set(re.findall(r"\bv?\d+(?:\.\d+){1,3}\b(?!%)", names))
    versions.update(re.findall(r"\b(?:v\d+\.\d+|\d+\.\d+\.\d+)(?:\.\d+)*\b", text))
    labels = {"security_type": story["security_type"]} if kind == "security" else {}
    return dict(**labels, kind=kind, title=story["title"], url=urls[0], urls=urls, original_titles=originals,
                entities=entities, versions=sorted(versions), summary=text[:240])


def coverage_index(history):
    by_url, titles = {}, []
    for record in history:
        if isinstance(record, str):  # Split legacy cover headlines.
            for topic in record.split("·"):
                titles.append((terms(topic), {"title": {"en": topic}}))
            continue
        for url in record.get("urls") or [record.get("url")]:
            if url:
                by_url.setdefault(canonical_url(url), record)
        for title in [*record["title"].values(), *record.get("original_titles", [])]:
            titles.append((terms(title), record))
    return by_url, titles


def prior_coverage(item, index, *, urls=None):
    by_url, titles = index
    keys = (canonical_url(url) for url in (urls if urls is not None else [item["url"]]))
    record = next((by_url[key] for key in keys if key in by_url), None)
    if record and record.get("versions"):
        # Rolling release pages can cover successive versions at the same URL.
        versions = {v.removeprefix("v") for v in record["versions"]}
        current = set(re.findall(r"\bv?(\d+(?:\.\d+){1,3})\b(?!%)", item.get("title", "")))
        if current and versions.isdisjoint(current):
            record = None
    if not record:
        tokens = terms(item.get("title", ""))
        record = next((r for keys, r in titles if same_event(tokens, keys)), None)
    if record:
        return {"date": record.get("date"), "title": record["title"].get("en"),
                "summary": record.get("summary", ""), "versions": record.get("versions", [])}


def shortlist(items, headlines, limit, per_source):
    index = coverage_index(headlines)
    log, ranked = [], []
    for number, item in enumerate(items, 1):
        item = dict(item, candidate_id=item.get("candidate_id", f"F{number:03d}"))
        prior = prior_coverage(item, index)
        signal = signals(item)
        entry = dict(candidate_id=item["candidate_id"], url=item["url"], title=item["title"],
                     source=item["source"], signal=signal)
        points = score(item, covered=bool(prior), signal=signal, trace=entry)
        entry.update(points=points, score=sum(points.values()))
        if item.get("published_at"):
            entry["published_at"] = item["published_at"]
        log.append(entry)
        if "security" in item.get("roles", []) and signal != "security":
            entry["decision"] = "no clear AI security connection"
            continue
        if prior:
            entry["previous"] = prior
            # A new timestamp may indicate a substantive edit to a rolling page.
            if prior["date"] and (item.get("published_at") or "")[:10] < prior["date"]:
                entry["decision"] = "already covered"
                continue
            item = dict(item, previous=prior)
        if signal == "security":
            # A patch or confirmed incident can follow an earlier warning at the same URL.
            item = dict(item, discovery="security")
        elif signal in DISCOVERY_MINIMUM and not prior and not entry.get("limited_scope"):
            item = dict(item, discovery=signal)
        if entry.get("limited_scope") or (prior and signal != "security") or signal in {"maintenance", "announcement"}:
            item = dict(item, low_priority=True)
            entry["low_priority"] = True
        ranked.append((entry, item))
    # Apply this before the per-publisher cap, then restore ordinary scoring
    # for leads outside the protected allocation.
    ranked.sort(key=lambda pair: (security_event(pair[1]), not pair[1].get("low_priority"), pair[0]["score"],
                                  pair[1].get("published_at") or ""), reverse=True)
    counts, groups, seen = Counter(), [], {}
    for entry, item in ranked:
        url, source = item["url"], item["source"]
        if url in seen:
            entry.update(decision="duplicate URL", grouped_id=seen[url])
            continue
        seen[url] = entry["candidate_id"]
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
            entry.update(decision="same event", grouped_with=match["url"], grouped_id=match["candidate_id"])
            if len(match.setdefault("also_reported", [])) < 3:
                match["also_reported"].append({"source": source, "url": url})
            continue
        # A single publisher may operate several subject feeds.
        publisher = "arXiv" if source.startswith("arXiv ") else source
        entry["publisher"] = publisher
        if counts[publisher] >= per_source:
            entry["decision"] = "source limit"
            continue
        entry["source_round"] = counts[publisher] + 1
        entry["ranking_score"] = ranking_score(entry["score"], counts[publisher])
        entry["penalty"] = entry["score"] - entry["ranking_score"]
        candidate = dict(item, score=entry["score"])
        groups.append((tokens, candidate))
        counts[publisher] += 1

    entries = {entry["url"]: entry for entry in log if "source_round" in entry}

    def priority(pair):
        entry = entries[pair[1]["url"]]
        # A minor release should not displace a stronger second story from another outlet.
        return (pair[1].get("low_priority", False), -entry["ranking_score"], entry["source_round"])

    for rank, (_, item) in enumerate(sorted(groups, key=lambda pair: -pair[1]["score"]), 1):
        entries[item["url"]]["raw_rank"] = rank
    groups.sort(key=priority)
    # Protect a small number of security leads even on crowded release days.
    # Keep comparable events in reader-value order inside each allocation.
    leads = [item for _, item in groups if item.get("discovery") == "security"]
    leads.sort(key=security_event, reverse=True)
    protected_items = leads[:6] + artificial_analysis.picks(item for _, item in groups if item.get("discovery") != "security")
    protected = {item["url"]: index for index, item in enumerate(protected_items)}
    groups.sort(key=lambda pair: protected.get(pair[1]["url"], len(protected)))
    for index, (_, item) in enumerate(groups):
        if item["url"] in protected:
            entries[item["url"]]["priority_slot"] = "security" if item.get("discovery") == "security" else "benchmark"
        entries[item["url"]].update(rank=index + 1,
                                    decision="shortlisted" if index < limit else "shortlist limit")
    return [item for _, item in groups[:limit]], log
