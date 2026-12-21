# AI Daily Brief — Editorial & Research Policy

This file defines the canonical process for every daily edition. `config/sources.yaml` defines the configurable source catalog and mandatory coverage floor. `config/source_roles.yaml`, `config/research_watches.yaml`, `config/intelligence.yaml` and `config/evals.yaml` define the advanced intelligence system.

## Automated execution contract (2026-12-21)

The quality requirements below remain authoritative. Their execution is split
across fixed stages, not delegated wholesale to a coding agent. This section
supersedes older procedural wording that asks the model to inspect every file,
run broad searches without a limit, update the repository or run tests itself.

- Python checks all configured feeds in parallel and prefetches at most 24 public
  pages. Mandatory checks come first. Up to three of the remaining slots
  are reserved for accessible journalism and counterevidence from different
  hosts. Long excerpts combine the lead with up to two relevant passages
  on methods, exclusions or results within 5,000 characters. The marker
  `[…]` separates passages. Record failures, truncation and missing context.
  The discovery window starts at the previous edition, with a two-day fallback.
- Codex reviews up to 50 candidates, the compact continuity packet and
  evidence excerpts. Research and independent review may each request one
  batched web search for unresolved material gaps. Research selects 4–7
  supported stories from at most 12 events. Coverage gaps must be disclosed;
  incomplete feed or excerpt coverage must never be reported as a complete sweep.
  The internal dossier targets 1,200 words, with an upper bound of 1,800 words
  and 18,000 characters including JSON and source URLs. It retains material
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

Material stories should include a **Signal vs. Hype** judgment informed by both supporting and disconfirming evidence.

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
Rank stories using engineering relevance, strategic impact, novelty, evidence quality and durability versus hype. Editorial importance belongs to the story, not the source that surfaced it. Prefer a small number of deeply explained high-signal stories over exhaustive aggregation.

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

### Fixed editorial pillars — required in every edition
1. **Business & Strategie / Business & Strategy** — separate article group.
2. **Modelle, Agents & Engineering / Models, Agents & Engineering** — separate article group.
3. **🔬 Konzept des Tages / Concept of the Day** — a practical lesson readers can use independently of the news.
4. **Was als Nächstes wichtig wird / What comes next** — 3–5 specific forward-looking, preferably testable developments or open questions. Never just repeat headlines.

### Audience and readability

Readers know everyday IT, use AI at work, develop software or operate systems.
Assume no knowledge of research papers, advanced mathematics or model internals.
Start from a recognisable task. Explain an unfamiliar term when it first matters.
Prefer one thought per sentence, active verbs and concrete actions. Aim for
12–20 words in ordinary sentences. Keep important limits, dates and evidence.

The independent review must record what it checked in each language, in the
lesson and in the graphics. Consider the cover, overview, stories, analysis,
outlook and weekly review. A reader should know what happened, why it matters
and what they can do. Report material obstacles to understanding with exact
paths. Only approve a clear edition. Sentence length alone is a writing aid.

### Headlines and reader value

The first story leads the edition. Its headline names the actor or product,
action and verifiable result in roughly 8–16 words. It must work on its own
in the archive. Keep scope, attribution and denominators accurate. Use the
deck for a concrete detail or limitation of that same story. The analysis
adds a consequence. Use the 60-second overview for three or four distinct
developments in up to about 130 words per language.

Write natural Swiss German and English with equivalent facts. Target 1,200–1,550
words per language, including the concept. Give each story a distinct title,
short paragraphs, a dated development, a decision affected, a practical check
and the strongest caveat. Include an experiment with a comparison, metric and
decision rule for the lead. Distinguish proposals from measured results.
The independent review checks these requirements in both languages.

### Required intelligence enhancements
For material stories, add when applicable:
- Evidence label.
- **Builder Action**: `Jetzt testen / Test now`, `Beobachten / Watch`, or `Abwarten / Wait`.
- Quantitative context.
- Contrarian evidence.
- Emerging signal.
- Links to prior concepts/storylines when they improve understanding.

### Benchmark hygiene and House Evals
For important model/inference releases, distinguish vendor benchmarks from independent tests. Compare practical dimensions where available: quality, task success, latency, cost, context length, memory/VRAM, hardware, deployment/local availability and licensing. End-to-end task results are more valuable than isolated benchmark scores for agents.

For materially important releases, the project may run small reproducible house evals defined in `config/evals.yaml`. Record methodology, pinned model/version/parameters, fixtures, raw failures where practical, latency and cost in `data/evals.json`. Never present house evals as universal truth. Never compare materially different harnesses without explicit qualification.

When comparable, highlight meaningful deltas between vendor claims, independent benchmarks and house results.

### Research Digest
Include a compact **Research Digest** when 1–2 new papers/research results have credible practical potential. Do not fill this section on quiet research days.

### Open Source Radar
Include a compact **Open Source Radar** when projects/releases have meaningful momentum or practical value. Evaluate more than stars: release activity, maintainer quality, adoption signals, documentation, reproducibility and production readiness.

### Builder Radar
Include **Builder Radar** when at least one item clears the practical-action threshold. Prefer 1–3 high-value actions over a long list. Follow up lifecycle items when evidence changes.

### Emerging Signals
Include an **Emerging Signal** callout/section when multiple current observations support a credible early trend. State evidence chain, confidence and what future evidence would strengthen or falsify it.

### Original analysis
At least one major edition theme should synthesize multiple developments into an original, evidence-grounded conclusion rather than merely summarizing sources. Clearly distinguish analysis from reported fact.

### Six-month thesis
For genuinely structural developments only, optionally include **6-Monats-These / Six-month thesis**: concise falsifiable prediction, confidence, rationale and invalidation evidence. Store active theses in `data/theses.json` and revisit them when evidence changes or the review date arrives.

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

Target a three-minute read of about 180–300 words in each language. Name the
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

- Give the editorial lead one dominant visual only when it explains the lead thesis.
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

### Approved presentation — starting with the 2026-09-25 edition
The approved default is the modern illustrated layout in `index.html`, `assets/editorial.css`, `assets/editorial.js` and `assets/library.css`: prominent Space Grotesk headings, Inter reading copy, graphite/navy reading surfaces, ice-blue navigation and mint actions, violet knowledge accents, an open typographic cover, compact summary cards and consistently aligned prose. Keep **In 60 Sekunden / In 60 Seconds** prominent and before the long editorial introduction. New daily editions supply content fragments; do not regenerate the site shell or restore older light/pastel, neon or serif-led presentation.

For the next edition, **2026-09-25**, and subsequent editions:

- Generate both language fragments using the rendering contract below. Shared styles automatically apply the approved layout to each new edition.
- Select an edition-specific quantitative comparison, aligned comparison matrix or worked decision example only when it adds information. Every specification supplies a question, takeaway and sources. Bar charts share a unit and zero baseline; matrices compare the same dimensions; decision examples show alternatives and identify the illustrated route. A cover can highlight a concrete finding from the edition. No slot requires an illustration.
- Store original vector assets in `assets/illustrations/`. Register the date in `data/covers.json` with translated `kicker` and `deck`, and, when a cover graphic is selected, `illustration: {src, alt: {de, en}, caption: {de, en}, sources: [{label, href}]}`. Use repo-relative paths, meaningful alternative text and original source links. The September 24 entry is a schema/style reference, not artwork to reuse for an unrelated story.
- Keep “What changed?” and “Why it matters” visually distinct from narrative paragraphs: explicit labels, decorative emojis, a contrasting background and an accent rule. Use chapter emojis as orientation cues; preserve existing editorial icons. Icons supplement text and do not replace labels or count toward the graphic budget.
- Include the cover metadata and illustration assets in the publication, together with the briefings and research audit. Record the visual plan and provenance in the edition audit. The publishing runner stages `assets/illustrations` alongside `briefings`, `weekly` and `data`.
- Keep “Archiv / Archive” for dated briefs. Register concepts with stable IDs and `briefing.de` / `briefing.en` paths; link concepts to `concept.html?id=<id>&lang=<language>`, not to an old edition. Place the complete explanation and its graphics inside `.concept` so the dedicated page includes them.
- Verify DE/EN at desktop and 320 px: title illustration loads, navigation opens the cover via `#edition`, summary and article remain readable, and the concept detail page retains the explanation, diagrams and sources.

### Rendering contract
- The daily heading hierarchy uses Space Grotesk bold for display titles and Inter bold for subsections and callout labels with fixed editorial roles (desktop / mobile): edition headline 56 / 34 px; chapter headings 32 / 26 px; story, emerging-signal and concept topics 28 / 24 px; concept subsections and compact summary/outlook card titles 20 / 18 px; callout labels 16 / 15 px. Shared variables in `assets/editorial.css` own these sizes; do not add edition-specific typography overrides.
- Use the shared graphite/navy dark theme in `assets/editorial.css`: ice-blue links, mint actions, violet knowledge panels and restrained warm evidence accents. Keep the cover open, with generous typography and a subtle rule rather than a bright boxed hero. All companion pages share this system. Keep diagrams and their labels readable against their authored canvas; avoid edition-specific light/pastel themes. Fonts are served locally.
- All daily chapters, including the quick overview and Emerging Signal, use the same emoji/title/rule header. Do not display chapter numbers or an edition contents menu. Keep existing chapter anchor IDs compatible with previously shared links.
- Place the Emerging Signal and Concept of the Day chapter headings above their panels. Feature panels share 24 px desktop / 20 px mobile inner padding. Chapter spacing is 48 px desktop / 36 px mobile, with 8 px between title and rule and 24 px before the following content; an optional section introduction sits between the rule and content.
- Concept topics use `h3`; their real subsections (what it is, how it works, an example and a practical check) use `h4`, rather than inline bold prefixes. Callout labels and evidence badges retain their separate visual roles.
- Do not display story priority badges such as “Focus” or “On the radar”: selecting a story already establishes its relevance. Preserve evidence and provenance labels; internal ranking and audit metadata remain available.
- Prefer concise, self-contained story titles. When a long title contains a second clause, a smaller deck may carry that clause, including its limitations. Never truncate a title, hide a caveat or drop wording to achieve a line limit. The daily normalizer can split an existing long title at a spaced dash while preserving emphasis and links.
- Keep chapter headings separate from chapter contents: use `h2.chapter` for the heading and `h3` for story titles. If grouping content in `section.chapter`, supply a direct `.section-kicker` label; the renderer converts it into the chapter heading without flattening the section.
- Separate signal-card titles from explanation text: use `h3.signal-title` and `p`, with optional `strong.signal-label` metadata. Do not put body text in a heading or rely on line breaks for typographic hierarchy.
- Display fonts belong to headings; paragraphs, evidence explanations and callouts use the body font. Verify DE and EN at desktop and 320 px, including that story paragraphs, source links and chapter anchors survive rendering.
- Use `<figure class="editorial-visual visual-{class}">` with a `figcaption` containing the visual class, provenance and source.
- Prefer semantic HTML/CSS/SVG generated in-repository for exact diagrams and charts; do not rasterize text-heavy graphics.
- Components must remain readable at 320 px, with horizontal flows becoming vertical rather than overflowing.
- If external media fails to load, the story text and caption must remain complete and the layout must not collapse.
- DE and EN editions must contain editorially equivalent visuals, numbers, caveats and provenance.

The per-edition research audit records `visual_plan`, including selected class, story, purpose, source/provenance and rejection reason for tempting but non-informative imagery.

## 10. Daily Research Audit
For every edition store an internal structured audit at `data/research/YYYY-MM-DD.json`. At minimum retain:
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
