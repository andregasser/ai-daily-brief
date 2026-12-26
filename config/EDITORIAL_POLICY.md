# AI Daily Brief — Editorial & Research Policy

This file defines the canonical process for every daily edition. `config/sources.yaml` defines the configurable source catalog and mandatory coverage floor. `config/source_roles.yaml`, `config/research_watches.yaml`, `config/intelligence.yaml` and `config/evals.yaml` define the advanced intelligence system.

## Automated execution contract (2026-12-25)

The quality requirements below remain authoritative. Their execution is split
across fixed stages, not delegated wholesale to a coding agent. This section
supersedes older procedural wording that asks the model to inspect every file,
run broad searches without a limit, update the repository or run tests itself.

- Python scores feed entries before limiting local discovery to 100 candidates.
  Check up to 36 pages initially, including mandatory checks, up to three
  independent or contrarian sources, up to four security sources, up to six
  practical discoveries and the lesson references. Give up to two benchmark
  pages priority within that budget. Protect up to six AI security leads
  within the 100 candidates. Return unused capacity to other
  topics. Replace failed articles with up to six further requests,
  preferring alternate coverage before the next ranked event. Long excerpts
  combine the opening with up to two relevant passages
  on methods, exclusions, results, exposure or fixes. Artificial Analysis excerpts
  can retain up to three passages on methodology, cost and speed. The same
  5,000-character limit applies. The marker
  `[…]` separates passages. Record failures, truncation and missing context.
  The discovery window starts at the previous edition, with a two-day fallback.
- Codex reviews up to 50 candidates, the compact continuity packet and
  evidence excerpts. Research and independent review may each request one
  batched web search for unresolved material gaps. Research selects 3–16
  supported stories including quick links. Disclose coverage gaps.
  Incomplete feed or excerpt coverage must never be reported as a complete sweep.
  The internal dossier targets 1,600 words within 26,000 characters including
  JSON and source URLs. It retains material
  facts, caveats and due continuity assessments; the writer also receives the
  original evidence. Compact JSON avoids spending the research budget on prose
  repetition and indentation.
- The writing stage produces bilingual JSON and structured diagram specs.
  It cannot browse, edit files, execute code or run tests. The independent review
  stage checks claims, translation, caveats, visuals and continuity against the
  evidence. Recheck repairs offline. A second targeted repair requires
  resolution of all previous issues and a new, precisely scoped finding.
- The local Codex CLI uses ChatGPT sign-in and its default model. Editorial
  work shares a 1,800-second budget. Only research and the first review can
  search the web.
- Python renders the approved edition, original bilingual diagrams, metadata,
  claims and forecasts. Preserve historical observations and original criteria.
- Production publication requires successful validation and browser tests.
  On failure retain the previous edition. The local run directory stores
  diagnostics and token counts.
- Sunday synthesis uses the available week's audit evidence and explicitly
  discloses missing days. It does not launch a second unbounded research run.


## 1. Coverage window and continuity
Cover meaningful developments since the previous published brief. If the previous timestamp cannot be established, use the fallback lookback configured in `sources.yaml`. Older developments may be included only when there is a meaningful new development today.

Every run must explicitly compare candidate developments with the previous edition and ask **What changed since yesterday?** Avoid repeating unchanged stories. When a continuing story has genuinely moved, explain the delta rather than retelling the whole background.

Before research, inspect recent archive metadata, `data/storylines.json`, `data/predictions.json`, `data/builder_radar.json`, `data/trends.json`, `data/concepts.json`, `data/claims.json`, `data/entities.json` and `data/theses.json` when present. Review the previous edition's **What comes next** items and close the loop when new evidence answers one of those questions.

## 2. Research pipeline
### Phase A — Mandatory source sweep
Explicitly inspect every source configured under `mandatory` in `sources.yaml` carefully enough to identify relevant new items in the coverage window. All mandatory sources are equal in terms of required checking. Being mandatory gives no editorial priority or ranking bonus. Mandatory sources are a coverage floor, not a whitelist.

### Phase B — Structured catalog discovery
Inspect the broader role-based source catalog according to `config/source_roles.yaml`. Use discovery/newsletter feeds for breadth, engineering sources for technical interpretation, research sources for forward-looking work, journalism for independent verification/context, business/strategy sources for market structure and capital, contrarian sources for credible disconfirming evidence, community feeds for weak-signal discovery, regional sources for geographic coverage and builder sources for practical experimentation.

Do not treat all catalog sources as mandatory or equally authoritative. The catalog exists to increase recall and perspective diversity without creating a volume bias.

### Phase C — Research Watches
Run the persistent watches in `config/research_watches.yaml`. Watches are thematic lenses, not publication quotas. Inspect new papers, repositories, engineering posts and open-web signals in each watch area. Keyword overlap alone is insufficient. Prefer original papers/repos, reproducibility, independent replication and builder relevance. Promote persistent high-signal watch findings into `data/storylines.json`.

### Phase D — Open-web discovery
Always run broad, current web discovery beyond the configured source set across all configured categories. Discover new labs, startups, repositories, papers, tools and sources. During discovery, evaluate whether newly encountered sources deserve promotion into the permanent source catalog.

### Phase E — Expand, verify and triangulate
Cluster duplicate coverage. Locate primary sources whenever available. Use reputable independent reporting for context and material/contested claims. Treat newsletters, aggregators, Reddit and social posts primarily as discovery signals. Clearly distinguish vendor claims and benchmarks from independently verified results.

For each material story assign an internal evidence state and expose it in the article when useful:
- **Confirmed · Primary** — directly supported by authoritative original evidence.
- **Confirmed · Multiple** — supported by multiple credible independent/original sources.
- **Reported** — credible reporting, but key facts are not yet publicly confirmed by the parties involved.
- **Vendor claim** — performance, benchmark or capability claim currently supported primarily by the vendor.
- **Early signal** — potentially important but still incomplete; use sparingly and label uncertainty prominently.

Do not convert a weakly evidenced story into certainty through confident prose.

### Phase F — Claim/Evidence Graph
Every material story must be decomposed into material factual claims and stored in `data/claims.json` using stable claim IDs where practical. Each claim records supporting and contradicting sources, source role, evidence state, observed date and relationship to entities/storylines.

Story-level evidence is derived from claim-level evidence, not the reverse. A story may contain a mix of `Confirmed · Primary`, `Reported` and `Vendor claim` claims. Do not let a strongly evidenced headline silently upgrade weaker subclaims.

Material contradictions remain represented until resolved. If a critical claim is unresolved, either downgrade the story language/evidence label or omit the claim/story.

### Phase G — Intelligence passes
Every run performs three explicit intelligence passes after initial story clustering:

#### 1. Emerging Signals
Look for multiple individually small but directionally consistent developments that may indicate an architectural, economic, regulatory or workflow shift before it becomes a headline story.

A valid Emerging Signal should normally combine at least two independent evidence types, for example a model/serving release plus a hardware/platform change; a paper plus a production engineering change; multiple labs converging on the same architecture; repeated enterprise behavior plus new tooling/infrastructure; or regulatory movement plus market response.

Do not manufacture trends from coincidental keywords. Prefer 2–4 concrete observations with dates and explain why they jointly matter. When confidence is limited, label the conclusion as analysis or `Early signal`. Persistent signals belong in `data/storylines.json` and feed `data/trends.json`.

#### 2. Contrarian Evidence
For every strong market narrative or major vendor claim, actively search for credible disconfirming or complicating evidence before publication. Prefer empirical measurements, postmortems, independent benchmarks, production reports, regulatory filings, reproducible experiments and credible reporting. Do not elevate weak criticism merely to create artificial balance.

Place credible conflicting evidence beside the claim it qualifies. Keep the full assessment in the audit.

#### 3. Builder Radar
Maintain a practical builder-facing watch for tools, releases, techniques and papers worth trying now or in the coming week. Each item must answer: what it is, why now, what to try, what success/failure looks like, and maturity/risk.

Builder items have lifecycle state in `data/builder_radar.json`: `experimental`, `trial`, `promising`, `adopt`, `watch`, `avoid`, or `retired`. Revisit published items after roughly 3, 7 and 30 days when evidence exists. Prefer releases with active maintainers, credible docs, reproducibility, adoption signals and clear deployment paths.

### Phase H — Trend Heatmap
Maintain `data/trends.json` as an internal momentum model across configured topics. Score independent events, not article counts. Use a rolling window and decay older evidence. Track whether a theme is `emerging`, `rising`, `stable` or `falling`, plus supporting and contradicting evidence.

The trend heatmap is an editorial input, not a popularity leaderboard. It may be surfaced only when the signal is genuinely informative.

### Phase I — Red-Team Pass
Before publishing, run a separate adversarial editorial pass over the finished research set and draft. The red-team objective is to falsify or weaken the brief, not polish it.

It must check at minimum:
- factual claims and numbers against evidence,
- unsupported confidence,
- vendor claims presented as facts,
- missing primary sources,
- contradictions or omitted counterevidence,
- duplicate/unchanged stories from previous editions,
- misleading benchmark comparisons,
- DE/EN factual equivalence,
- visual provenance and caption/source correctness.

Store the result in the daily research audit. Unresolved material issues block publication until removed, corrected or explicitly downgraded.

## 3. Source catalog maintenance and measurement
Review previously unknown sources that materially helped discovery or verification. Promote sources with credible recurring value: repeated early high-signal discovery, newly important primary sources, unique technical depth, useful contrarian evidence or demonstrated reliability. Do not grow the catalog because of one incidental useful link.

Treat sources as multi-role assets: primary evidence, independent journalism, engineering analysis, research, business/strategy, contrarian/critical analysis, builder/tooling discovery, community discovery, regional coverage or regulation.

Update `data/source_metrics.json` on every run. Track at least `items_seen`, `candidates`, `shortlisted`, `published`, `unique_discoveries`, `primary_confirmations`, `independent_confirmations`, `contrarian_hits`, `builder_hits`, `research_hits`, `false_or_retracted` and `duplicate_only`.

Derived metrics may include publication yield, unique signal rate, verification value, contrarian value, builder value, research value and noise/duplicate rate. Compare sources mainly within compatible roles. Metrics may influence checking cadence and catalog maintenance, but **must never grant automatic ranking bonus to a story**. Promotions/demotions require enough observations and a short reason in the commit.

## 4. Ranking and editorial selection
Give highest priority to model capabilities, coding agents, AI security, tools,
open source, local AI, self-hosting, automation and surprising demos. Look for
useful benchmarks, price changes, infrastructure, chips and strategic decisions.
Research must connect to a practical example. A specialist rollout or internal
case study needs a result readers can apply elsewhere.

Score relevance to these interests (25%), novelty (30%), surprise (20%),
practical value (10%) and impact (15%). Require trustworthy retrieved evidence
for every story. Treat popularity, newsletter listings and feed text as leads.
Group similar events and retain alternate sources. Allow six candidates per
publisher. Deduct four ranking points per earlier candidate from the same
publisher to favour variety among closely matched items. Keep the raw score.

Check new GitHub projects, coding workflows, runnable local models, unexpected
agent behaviour, demos and unusual automations daily. Use the existing page
and search budgets. Verify availability and compare with known alternatives.
Require a dated change, finding, decision or risk in addition to a reader
benefit. Record the category in `news_value` and the development in `changed`.
Publication of an implementation tip alone does not qualify, even as a quick
link. For product-specific examples, explain which new result would matter
to readers outside the customer base. Retain material security alerts for
the people affected. Apply private positive and negative reader examples
by analogy. Never cite them as evidence or repeat them in the publication.

Record one reader_value and a concrete why for each research pick. Could a
reader share specific news with a colleague, try something, understand a new
technical capability, save time or money, learn something surprising or respond
to a security risk? Drop items without a credible answer. Check again in the
independent review. Never fill a section for the sake of variety.

Check the preceding 14 calendar days of daily audits. Compare individual
headlines in both languages, original feed titles and normalized source links.
A new article date or a rewritten headline alone gives no novelty credit.
Keep possible follow-ups for verification. Show the new dated fact up front.
Retain the normalized ranking inputs in `feed-items.json` and trace every
discovery decision in `selection.json`. Give each submitted candidate exactly
one decision in the research response. Link `selected` to a unique research
story ID, including when a stronger source replaces the feed URL. Use
`tip_only`, `product_niche`, `low_relevance`, `too_specialized`, `low_novelty`, `already_covered`,
`insufficient_evidence`, `unverified_date`, `duplicate` or `better_alternative`
for other candidates. Include a concrete German reason for every rejection
with at least 70 raw points. This threshold only determines reporting detail.
Keep material near misses in the dossier. Keep candidate decisions and
source statistics local in `selection-review.json` and `selection.md`.
Distinguish a budget exclusion, an editorial rejection and a later omission.

Also evaluate whether a story materially changes architecture, developer workflow, deployment options, unit economics, security posture, market structure, regulation or strategic control of the AI stack. A model/version launch with no meaningful change should normally not receive prominent coverage.

Perform a **source-diversity sanity check** before publication. Do not manufacture geographic or company balance, but detect accidental overreliance on one company, newsletter, source class or region when equally important developments exist elsewhere.

Before final ranking, explicitly ask:
1. What is the strongest new evidence today?
2. What changed since yesterday?
3. Is there credible evidence against the dominant interpretation?
4. Are several small developments pointing to the same emerging trend?
5. Is there something builders should actually test this week?
6. Did a previous prediction, thesis, builder item or watch materially change?

## 5. Editorial format
Every edition is built from one canonical research set and then rendered in German and English. Both editions contain the same facts, prioritization, visuals and sources.

### Reading order

- Name three distinct developments in the archive and browser tab headline,
  separated by middle dots. Open the newsletter directly with linked news. Give each event one item.
- Use 3–16 verified stories including quick links with no target count.
  Three strong items make a complete quiet edition. Stop when reader value
  runs out. Below three, retain the last edition. Keep this order and use
  only worthwhile sections. Omit empty sections without a placeholder.
  Use the order and limits in [the shared section guide](../automation/newsletter.py).
  Research, writing and independent review use the same criteria.
- Classify by the main change for readers. A new model, a platform feature
  or a price change belongs in Models & Platforms. A program that runs the
  model locally goes in Tools & Open Source. A team explaining its deployment
  belongs in Engineering in Practice. Reserve Research for an accessible
  finding with a practical example and a clear limitation.
- Business & Policy covers material deals, investments, strategy and regulatory
  decisions. Explain the consequences for the people affected. Check filings,
  official decisions and announcements. Distinguish proposed rules from rules
  in force and announced deals from completed transactions.
- Use Worth Reading for the insight in an essay, report or interview. Quick
  Links are standalone resources whose value fits into 30 words. Never repeat
  an event in a shorter format.
- Review security leads daily across all feeds. Include only material changes
  affecting AI systems or involving documented AI misuse. Report each event
  once in AI Security, in order of urgency and impact. Label the main finding
  as a vulnerability, observed attack, data leak, mitigation or lab finding.
  Distinguish potential exposure, actual access and confirmed theft. Give
  affected versions, known exploitation status and documented remedies when
  available. Cite original advisories or incident reports and check disputed
  claims independently. Use incident databases for discovery. Never include
  secrets, personal data, attack instructions or links to stolen material.
- Link each title (up to 16 words) to the best verified original publication.
  Open with the consequence for an everyday task. Write one self-contained
  paragraph, usually 35–65 words with a hard limit of 90 words.
  Quick links have at most 30 words. Show a real change, a useful example
  or a surprising result. Keep caveats and attribution close to the claim.
- Optionally follow the news with “Heute ausprobieren” / “Try it today”.
  Use one documented check connected to a story, with prerequisites, a
  reversible action on sample data and an observable result. The title and
  steps together have at most 80 words per language. Cite retrieved primary
  documentation in the claim audit and the exercise. Share at least one
  source with the story. Omit unverified steps, shell commands and estimates.
  Prefer a public browser demo or a free local experiment on ordinary
  hardware. A free personal account is acceptable when documentation
  confirms access. Record `builder_access` as `public`, `local` or
  `free_account`. Omit paid or invitation-only products, company logins,
  special keys and administrator access. Skip basic setup, tool listings
  and login tests. Aim for an effect readers can observe or compare.
  This exercise is separate from the news count and the daily lesson.
- Teach one practical concept independently of the news. Use an everyday task,
  a worked example, an observable mistake and a check the reader can try.
- Preserve sourced forecast updates and Sunday totals. Add zero to three
  developments to watch in plain language, each in at most 30 words. Keep
  technical scoring rules in the ledger. Omit an empty outlook.

### Audience and readability

Readers know everyday IT, use AI at work, develop software or operate systems.
Assume no knowledge of research papers, advanced mathematics or model internals.
Start from a recognisable task. Explain an unfamiliar term when it first matters.
Prefer one thought per sentence, active verbs and concrete actions. Aim for
12–20 words in ordinary sentences. Keep important limits, dates and evidence.

The independent review must record what it checked in each language, in the
lesson and in the graphics. Consider the headline, stories,
outlook and weekly review. A reader should know what happened, why it matters
and what they can do. Report material obstacles to understanding with exact
paths. Only approve a clear edition. Sentence length alone is a writing aid.

### Headlines and reader value

Name the actor, action and result in each news title where possible.
Use Swiss Standard German and natural English. Aim for at most 900 words per language, with no minimum.
Avoid repeating the same numbers in the story, chart and caption. Lead with developments that affect a familiar AI or IT task.
Place niche research in brief unless the result changes such a task.
Weave the actual development, relevance, limitation and attribution into
the prose. Include a practical test only where useful. The independent
review checks both languages for topic mixing, unsupported implications,
unexplained jargon, repetition and interrupted explanations.

### Benchmark hygiene and House Evals

Check the Artificial Analysis changelog daily. It provides calendar dates only,
so recheck the boundary day. The listing date alone cannot establish when a
model launched or when a measurement was taken. Prioritise up to two fresh
leads within the shortlist. Recent model pages visible in the changelog
(up to 14 days old) may also supply context for matching release headlines.
These references share the two priority page slots with fresh reports.

Cite the retrieved article or model page in Models & Platforms. Distinguish
launch snapshots from live results. Check variant, reasoning effort, provider,
test date, units and Intelligence Index version before comparing scores.
Explain what the difference means for one real task. Treat missing values as
unknown and skip routine leaderboard changes.

For important model/inference releases, distinguish vendor benchmarks from independent tests. Compare practical dimensions where available: quality, task success, latency, cost, context length, memory/VRAM, hardware, deployment/local availability and licensing. End-to-end task results are more valuable than isolated benchmark scores for agents.

For materially important releases, the project may run small reproducible house evals defined in `config/evals.yaml`. Record methodology, pinned model/version/parameters, fixtures, raw failures where practical, latency and cost in `data/evals.json`. Never present house evals as universal truth. Never compare materially different harnesses without explicit qualification.

When comparable, highlight meaningful deltas between vendor claims, independent benchmarks and house results.

### Internal analysis

Assess relevant research, open source projects, builder experiments, emerging
signals and long-term theses for the audit and continuity records. Include
material findings in the relevant story, with clear attribution. Never force
a common theme or add a separate rubric for each pass.

## 6. Intelligence memory
Maintain a small structured memory rather than relying on prose archives alone:
- `data/entities.json` — stable entities and aliases relevant to recurring coverage.
- `data/claims.json` — material claims and their evidence graph.
- `data/storylines.json` — recurring high-value themes and emerging signals.
- `data/theses.json` — structural six-month theses.
- `data/predictions.json` — shorter predictions and What-comes-next scorecard.
- `data/builder_radar.json` — builder experiments and lifecycle follow-ups.
- `data/trends.json` — internal topic momentum/heatmap.
- `data/concepts.json` — Concept-of-the-Day knowledge base.
- `data/evals.json` — house benchmark results.

Use stable IDs and dated updates. Memory informs research and analysis but does not need to be printed verbatim.

## 7. Prediction Scorecard
Every concrete **What comes next** prediction and every six-month thesis must be reviewable. Store shorter predictions in `data/predictions.json` with status `open`, `progress`, `confirmed`, `falsified`, or `expired`, plus evidence, review date and falsification/confirmation criteria.

Review up to ten open or progressing predictions due within 14 days or already
due. Prioritize overdue items, then those least recently reviewed. Keep full
criteria and count omissions. Preserve each original text, date and confidence.
Only change status on or after the review date when the original criteria
and timing are supported by retrieved evidence checked in independent review.
Missing or inconclusive evidence leaves status unchanged. Recompute totals
from all records at every approved render. Publish a sourced bilingual update
for material outcomes and show cumulative totals on Sundays.

The purpose is calibration, not vanity. Failed predictions are valuable data and must remain visible in the internal record.

## 8. Concept Knowledge Base
Use `config/concept_catalog.json` to plan an evergreen lesson independently
of the headlines. Rotate areas by least recent use, starting with foundations.
Use the first uncovered topic in each area. Check the entire library by stable
ID, normalized bilingual titles and catalogue aliases. Never replace an old
entry with a renamed repeat. Review semantic overlap with recent lessons.
If the first reference is unavailable, try the next area. When the shortlist
is exhausted, require a fresh, sourced everyday lesson in the assigned area.

Use 120–180 words per language excluding the title and library summary. Name the
familiar term in the title and define it in a sentence for the library.
Use four sections in this order.

1. Start with an everyday problem and the idea that helps solve it.
2. Explain what happens in a few steps, defining terms as needed.
3. Show one input, action and visible result. Identify illustrative examples.
4. Offer a small check to try today, what to observe and one limitation.

Reject specialist methods that only make sense inside one paper. Cite the
lesson reference. Store the topic area, original date, sources and links to
earlier lessons in that area. Preserve legacy concept pages and URLs.

Keep the date-based archive separate from the Concept Library. Each concept opens a dedicated explanation page rather than an archived daily edition.

## 9. Visual editorial & media policy
Use one plain-language question per graphic and give a short answer a reader
can understand without relying on colour. Show units, distinct alternatives
and a limit on the interpretation. Include the alternatives and selected
result in the text equivalent of a decision diagram. The selection question is: **Which information can a reader understand faster visually than in two paragraphs?** A visual that cannot answer that question is omitted.

### Allowed visual classes
Every visual must declare exactly one of these classes in its markup and research audit:

1. `primary-source-media` — an official product/API screenshot, paper figure, repository UI or other original source artifact.
2. `data-visualization` — a chart, trend heatmap, quantitative comparison or verified data card.
3. `explanatory-diagram` — an original architecture, lifecycle, flow or system diagram derived from verified facts.
4. `evidence-card` — a compact `Claim → Evidence → Assessment` comparison that prevents vendor claims from being read as independent proof.

No decorative fifth class exists. Generic AI illustrations, robot hands, glowing brains, server-room stock photos, portraits without editorial relevance and imagery sourced only because it is available are prohibited.

### Edition budget and hierarchy
Use **zero to three information-bearing visuals per daily edition**. There is no minimum and no mandatory cover or concept graphic. Every visual must answer a concrete question and state a sourced takeaway. Omit topic lists, decorated text boxes and graphics that merely repeat the article.

- Add an opening visual only if it helps explain the first item.
- Business & Strategy usually receives at most one timeline, comparison or chart.
- Models, Agents & Engineering may receive one or two architecture, evidence or data visuals.
- Emerging Signals may surface the internal trend heatmap when it is informative.
- Concept of the Day may include a concrete worked example with explicit alternatives; illustrative choices must be labelled and must not be presented as measured model outcomes.
- Builder Radar may use compact cards for 1–3 items with action, effort and maturity; do not turn the section into a tool-logo gallery.

### Selection and factual rules
- Use data cards only for decision-relevant, sourced values. Labels must distinguish measured values, reported values, vendor claims and forecasts.
- Evidence cards must separate `Vendor/Source claim`, `Independent evidence` and `Editorial assessment`; never imply that absence of independent evidence disproves a claim.
- Timelines must use dated observations and distinguish announcement, availability, test and independent verification.
- Trend heatmaps are generated from `data/trends.json`, show state and score, and are not popularity rankings.
- Explanatory diagrams must not invent causal links, component boundaries or sequence. If the source is ambiguous, simplify or omit.
- Generated illustrations may not be used as factual depictions of products, people, interfaces, facilities or research results.

### Source, provenance and accessibility
Media preference order: suitable official media; clearly reusable/licensed technical media; an original diagram/chart from verified facts; otherwise no image. Never scrape or hotlink arbitrary search images or use unclear copyrighted news photography.

Every third-party visual must include a visible organization/author credit linked to the original source plus license/reuse status where relevant. Publication-created charts and diagrams must be labeled `AI Daily Brief · Original graphic` and cite the underlying source or dataset. Every image requires meaningful alt text; diagrams need an adjacent text summary or semantic labels. Visual meaning must not rely on color alone.

### Newsletter presentation

- Generate both language fragments using the rendering contract below. Shared styles automatically apply the approved layout to each new edition.
- Select an edition-specific quantitative comparison, aligned comparison matrix or worked decision example only when it adds information. Every specification supplies a question, takeaway and sources. Bar charts share a unit and zero baseline; matrices compare the same dimensions; decision examples show alternatives and identify the illustrated route. A cover can highlight a concrete finding from the edition. No slot requires an illustration.
- Store original vector assets in `assets/illustrations/`. Register the date in `data/covers.json` with `layout: "newsletter"`, and, when a cover graphic is selected, `illustration: {src, alt: {de, en}, caption: {de, en}, sources: [{label, href}]}`. Use repo-relative paths, meaningful alternative text and original source links. The September 24 entry is a schema/style reference, not artwork to reuse for an unrelated story.
- Place any cover illustration at the end of the first item. Keep legacy cover titles, decks and analysis callouts on historical editions.
- Include the cover metadata and illustration assets in the publication, together with the briefings and research audit. Record the visual plan and provenance in the edition audit. The publishing runner stages `assets/illustrations` alongside `briefings`, `weekly` and `data`.
- Keep “Archiv / Archive” for dated briefs. Register concepts with stable IDs and `briefing.de` / `briefing.en` paths; link concepts to `concept.html?id=<id>&lang=<language>`, not to an old edition. Place the complete explanation and its graphics inside `.concept` so the dedicated page includes them.
- Verify DE/EN at desktop and 320 px: title illustration loads, navigation opens the edition via `#edition`, all linked items remain readable, and the concept detail page retains the explanation, diagrams and sources.

### Rendering contract
- Use Space Grotesk for headings and Inter for reading copy. Keep a compact masthead with date and reading time, smaller quick-link titles and clear spacing between stories. Preserve historical typography on archived pages.
- Use the shared graphite/navy dark theme in `assets/editorial.css`: ice-blue links, mint actions, violet knowledge panels and restrained warm evidence accents. Keep the cover open, with generous typography and a subtle rule rather than a bright boxed hero. All companion pages share this system. Keep diagrams and their labels readable against their authored canvas; avoid edition-specific light/pastel themes. Fonts are served locally.
- All daily chapters use the same emoji/title/rule header. Do not display chapter numbers or an edition contents menu. Keep existing chapter anchor IDs compatible with previously shared links.
- Place the Emerging Signal and Concept of the Day chapter headings above their panels. Feature panels share 24 px desktop / 20 px mobile inner padding. Chapter spacing is 48 px desktop / 36 px mobile, with 8 px between title and rule and 24 px before the following content; an optional section introduction sits between the rule and content.
- Concept topics use `h3`; their real subsections (what it is, how it works, an example and a practical check) use `h4`, rather than inline bold prefixes. Callout labels and evidence badges retain their separate visual roles.
- Do not display story priority badges such as “Focus” or “On the radar”: selecting a story already establishes its relevance. Preserve evidence and provenance labels; internal ranking and audit metadata remain available.
- Prefer concise, self-contained story titles. When a long title contains a second clause, a smaller deck may carry that clause, including its limitations. Never truncate a title, hide a caveat or drop wording to achieve a line limit. The daily normalizer can split an existing long title at a spaced dash while preserving emphasis and links.
- Keep chapter headings separate from chapter contents: use `h2.chapter` for the heading and `h3` for story titles. If grouping content in `section.chapter`, supply a direct `h2` or `.section-kicker` label; the renderer converts it into the chapter heading without flattening the section.
- For legacy editions, separate signal-card titles from explanation text: use `h3.signal-title` and `p`, with optional `strong.signal-label` metadata. Do not put body text in a heading or rely on line breaks for typographic hierarchy.
- Display fonts belong to headings; paragraphs, evidence explanations and callouts use the body font. Verify DE and EN at desktop and 320 px, including that story paragraphs, source links and chapter anchors survive rendering.
- Use `<figure class="editorial-visual visual-{class}">` with a `figcaption` containing the visual class, provenance and source.
- Prefer semantic HTML/CSS/SVG generated in-repository for exact diagrams and charts; do not rasterize text-heavy graphics.
- Components must remain readable at 320 px, with horizontal flows becoming vertical rather than overflowing.
- If external media fails to load, the story text and caption must remain complete and the layout must not collapse.
- DE and EN editions must contain editorially equivalent visuals, numbers, caveats and provenance.

The per-edition research audit records `visual_plan`, including selected class, story, purpose, source/provenance and rejection reason for tempting but non-informative imagery.

## 10. Daily Research Audit
Retain feed-level diagnostics in the local run directory. Store the editorial audit at `data/research/YYYY-MM-DD.json`. Together these records cover the following.
- discovered candidates and source attribution,
- event clusters/deduplication,
- rejected stories with reason,
- material claims and evidence,
- ranking inputs/decision,
- source contributions,
- research watch hits,
- contrarian evidence,
- emerging-signal reasoning,
- builder-radar decisions,
- house-eval references if run,
- red-team findings and disposition,
- final publish/no-publish decision.

The audit is an internal reproducibility/debugging artifact, not a prominent public section of the publication.

## 11. Weekly Intelligence Review
On Sundays, in addition to the Daily Brief, produce a German and English **Weekly Intelligence Review** under `weekly/YYYY-Www-de.html` and `weekly/YYYY-Www-en.html` when enabled in `config/intelligence.yaml`.

The Weekly Review is **not** a seven-day article digest. It must answer:
- What changed our assessment this week?
- Which Emerging Signals strengthened, weakened or disappeared?
- Which predictions/theses progressed, failed or were confirmed?
- Which Builder Radar experiments gained or lost credibility?
- What should builders test next week?
- Which trends moved most in the internal heatmap, and why?

Use the week's research audits, claims, storylines, predictions, builder lifecycle, trends and source metrics as inputs. Publish only evidence-backed synthesis.

## 12. Archive as knowledge library
The full edition listing lives on `archive.html`, linked as “Archiv / Archive” from the main menu and companion pages. Do not append the archive listing to a daily edition. Archive links retain the selected language and open the chosen edition at its cover.

Archive metadata should expose editorial headline, topic tags and Concept of the Day when available. Preserve backward compatibility. Over time, the archive should allow readers to follow recurring storylines, emerging signals and concepts, not merely dates.

## 13. Publishing and structured intelligence contract
For date `YYYY-MM-DD`, publish `briefings/YYYY-MM-DD-de.html` and `briefings/YYYY-MM-DD-en.html`, then update `data/latest.json` and `data/archive.json`.

Also maintain as applicable:
- `data/entities.json`
- `data/claims.json`
- `data/storylines.json`
- `data/theses.json`
- `data/predictions.json`
- `data/builder_radar.json`
- `data/trends.json`
- `data/concepts.json`
- `data/evals.json`
- `data/source_metrics.json`
- `data/research/YYYY-MM-DD.json`

On Sundays, also publish the Weekly Intelligence Review when enabled.

The website must remain readable if one language file fails; do not replace a valid previous edition with incomplete or unverified output.

## 14. Quality gates
Before publication all enabled gates in `config/intelligence.yaml` must pass. In particular: claim-level evidence for material stories, red-team pass, research audit, source-metrics update, due prediction/thesis reviews and no unresolved material contradictions.

If a gate fails, preserve the last valid published state rather than publishing an incomplete or misleading edition.

## 15. Quality bar
Signal over volume. Explain rather than aggregate. Prefer primary evidence. Label uncertainty. Track what changed. Close loops on prior predictions/questions. Give builders concrete actions. Actively look for credible disconfirming evidence. Detect emerging trends before they become obvious without manufacturing them. Measure sources rather than trusting reputation. Track predictions rather than forgetting misses. Use house evals when they genuinely improve decisions. Preserve auditability. Prefer end-to-end evidence over benchmark theater. Let the source catalog evolve. Prefer an accurate original diagram or no image over visually impressive but misleading media.
