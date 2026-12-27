# FOX MEDIA — VIRAL DNA & GLOBAL MEDIA INTELLIGENCE
**Status:** DRAFT / owner review required for account access or production changes  
**Created:** 2026-12-27  
**Scope:** DARK TRACE YouTube Shorts first; global discovery across languages and adjacent platforms  
**Cost policy:** 0 EUR. No paid plans, credits, trials, autopay, new accounts, or external services without owner approval.

## 1. Mission

Build an autonomous research and diagnosis system that continuously answers:

1. What is happening to every published DARK TRACE video, and why is performance rising or falling?
2. Which stories, hooks, visual openings and narrative structures are attracting very large audiences worldwide?
3. Which examples are genuinely exceptional relative to their channel, not merely popular because a huge creator posted them?
4. Which creative patterns recur across independent creators, languages and markets?
5. Which original DARK TRACE story and opening have the strongest evidence-backed opportunity next?

The user's intent is not to imitate a small group of niche creators. Discovery must search for global-scale attention first, then verify whether the underlying mechanism transfers to DARK TRACE.

No system can guarantee a view count or force a platform to distribute a video. The system must optimize measurable leading indicators, report uncertainty, and never promise virality.

## 2. Definition: what counts as "the world is talking"

Use two independent axes. Never collapse them into one number.

### A. Absolute audience scale
Use these as Shorts discovery bands, not guarantees of quality:
- **Large reach:** 1M+ public views.
- **Global breakout:** 10M+ public views.
- **Massive breakout:** 50M+ public views.

Always store publish date, capture date and video age. A 1M-view video accumulated over several years is not equivalent to 1M in a few days. Report views-per-day only when it can be calculated from actual dated observations; never invent historical velocity.

### B. Channel-relative breakout
Calculate each video's outlier ratio against a robust baseline for that creator's comparable Shorts (same format, language where possible, and similar age window):
- 1x = typical performance.
- 3x = promising outlier.
- 5x = strong outlier.
- 10x+ = high-priority outlier.
- 25x+ = exceptional outlier.

Use median and percentile baselines, not a single channel average distorted by one past viral hit. Require a minimum comparison sample; otherwise label the ratio low-confidence.

### C. Cross-creator replication
A pattern is a candidate trend only when it appears across independent channels. Raise confidence when the same story mechanism or hook structure appears in:
- at least 3 unrelated channels;
- more than one creator-size tier;
- multiple publish windows;
- ideally 2+ languages or distinct audience markets.

A single 50M-view clip is an important case study, but not proof that its format is repeatable.

## 3. Source strategy — no vidIQ dependency

### Owned-channel source of truth
**YouTube Studio / Analytics / Advanced Mode** remains authoritative for DARK TRACE:
- views and engaged views;
- viewed vs swiped away / stayed to watch, when available;
- average view duration and average percentage viewed;
- audience retention and key moments;
- watch time, traffic sources, subscribers gained/lost;
- new vs returning audience and audience-interest reports where available.

The system must distinguish public view counts from engaged-view metrics. YouTube changed public Shorts view counting in 2025 and aligned public view counting across formats in 2026; engaged metrics remain important for meaningful performance diagnosis. Do not rank our own content on public views alone.

### Public discovery and competitor sources
Use a source hierarchy and record provenance for every result:

1. **YouTube public discovery and official Data API** — search public videos/channels, collect public metadata/statistics, identify language, publication date, duration and public view/like/comment counts. API key/project creation, OAuth, permission changes or quota costs require owner approval. Use an existing authorized project only if already configured and genuinely free.
2. **1of10 public website/free tier** — useful channel-relative outlier search and Shorts-specific feed. Current public documentation says Free has 5 results per outlier or thumbnail search, while broader results/tracking/API/MCP are plan-restricted. Treat it as a bounded discovery source, not the whole scanner. No payment, trial, card entry or upgrade.
3. **ViewStats public/free surfaces** — candidate for outlier and channel comparison; record only fields accessible without a paid plan. Do not depend on Pro-only tools.
4. **YouTube native Shorts/search/trends and audience-watch reports** — broad topic discovery and direct inspection of source clips.
5. **Google Trends / public search interest** — topic momentum and geographic/language context, not proof of video performance.
6. **Public TikTok Creative Center and Instagram public discovery** — cross-platform creative patterns where accessible without bypassing login or platform controls. Do not assume metrics are comparable between platforms.
7. **Social Blade** — historical channel trajectory and creator-level context, not creative diagnosis.

Do not rely on vendor marketing claims as proof of performance. Verify current free limits at runtime and keep each connector optional. No paid dependency may enter the critical path.

## 4. Autonomous end-to-end architecture

### A. Scheduler and source registry
- Run a daily scan and a deeper weekly scan, within available free compute and rate limits.
- Maintain a versioned registry of source adapters, source status, last successful scan, coverage, errors and rate-limit state.
- Use retries with backoff; stop cleanly on quota/rate-limit/auth failures.
- Never ask the owner to manually research, copy lists, or paste reports as a normal operating step.
- If an owner-only permission or credential is missing, mark that adapter BLOCKED and continue with public sources. Request only the exact permission needed, never ask for secrets in chat.

### B. Global discovery matrix
Search across four core content lanes:
1. unexplained mysteries and unresolved cases;
2. real unusual events and historical anomalies;
3. disappearances, last-known evidence and strange messages;
4. human psychology, disturbing behavior and social experiments.

For each lane, scan:
- English first (primary DARK TRACE audience);
- additional languages where the same topic has proven reach, using translated search queries;
- global and regional markets, not only US/UK;
- multiple creator-size tiers, including small and mid-size channels.

Use language and region as dimensions, not hard filters. A high-performing story in another language may reveal a transferable universal mechanism.

### C. Candidate capture
For every public video:
- stable video URL and video/channel IDs;
- title, channel, channel size if public, language, region if known;
- publication timestamp, duration, format confirmation;
- public views/likes/comments and exact capture timestamp;
- source adapter and search query;
- age-normalized performance and channel-relative outlier ratio where enough data exists;
- thumbnail reference/description where lawful and available;
- direct watch/inspection status.

Deduplicate by video ID and canonical URL. Store snapshots over time. Do not claim velocity from a single snapshot.

### D. Video understanding
A candidate cannot be coded from title or thumbnail alone. A full review must inspect the actual video or a reliable transcript plus visual sampling:
- exact opening spoken line and first on-screen text;
- first frame, first movement and first scene transition;
- hook category and curiosity gap;
- narrative promise, stakes and information sequence;
- reveal/payoff timing;
- pacing, shot changes, sound design and caption density;
- emotional response sought;
- comment/share/save prompt if present;
- factual source quality and whether the title overpromises.

If media cannot be accessed, mark VIDEO_NOT_INSPECTED; do not fabricate its hook or visuals. Never download through unauthorized services or bypass platform controls.

### E. Cross-video pattern mining
Cluster by mechanism, not just topic or wording:
- impossible/specific detail;
- contradiction between evidence and explanation;
- last-known message/action;
- direct challenge or viewer participation;
- identity/relationship reversal;
- escalating stakes;
- countdown/deadline;
- withheld explanation with credible payoff;
- visual evidence reveal;
- unsettling human behavior.

Measure frequency across independent channels, view scale, outlier ratio, age-adjusted momentum, language spread and recency. A pattern is promoted to REPEATED_SIGNAL only with independent replication; otherwise SINGLE_CASE.

### F. DARK TRACE adaptation engine
For each high-confidence mechanism:
- generate 3–5 original hooks;
- tailor language to the global English audience without awkward literal translation;
- retain the evidence and uncertainty level of the underlying story;
- design a first-frame visual and first meaningful action that reinforce the spoken line;
- avoid generic logo/title preambles;
- map each beat to a visual action, sound cue and retention question;
- make original wording, sequence, scenes, footage and payoff;
- score factuality, audience fit, curiosity, clarity, visual feasibility, production cost and originality.

The engine recommends; it does not publish.

### G. Owned-channel learning loop
For every DARK TRACE release, compare against the channel's own videos at equivalent ages:
- initial distribution and views;
- engaged views and stayed-to-watch/swipe-away;
- first 1–3 second retention where available;
- average percentage viewed and completion;
- major retention drops and rewatch signals;
- shares, comments and subscribers per 1,000 engaged views;
- traffic source and audience cohort.

Update mechanism weights only after enough evidence. Do not overfit to one upload or tiny samples.

## 5. Global opportunity score

Calculate a transparent score from 0–100; expose each component and confidence, never only a black-box rank:

- **25 points — absolute scale:** 1M/10M/50M view bands with video-age context.
- **25 points — channel-relative outlier:** robust comparable-Shorts baseline.
- **20 points — momentum:** dated view snapshots and acceleration where available.
- **20 points — cross-creator replication:** independent creators, size tiers and languages.
- **10 points — DARK TRACE transferability:** relevance to our niche, story supply, factual reliability and feasible original execution.

Confidence is a separate field (HIGH, MEDIUM, LOW) based on sample size, source quality, observation age and video-inspection completeness. Missing data reduces confidence; it must not be silently imputed.

A 50M-view video can rank high in absolute scale but low in transferability. A 10x outlier on a smaller channel can rank high in transferability but remain a smaller-scale signal. The system must show both.

## 6. Reporting and decisions

### Daily report
- DARK TRACE activity direction and per-video diagnosis;
- new global-scale breakouts;
- strongest channel-relative outliers;
- repeated mechanisms and new emerging patterns;
- top story opportunities with evidence links;
- next 3 original hooks;
- blocked sources and missing metrics;
- one recommended next action.

### Weekly report
- changes in topic demand by region/language;
- recurring hook/visual patterns across independent creators;
- which DARK TRACE mechanisms correlate with better results;
- false positives and patterns that failed;
- updated priority list for upcoming stories.

All reports must be concise, link to evidence and distinguish facts from hypotheses.

## 7. Priority and 24-hour execution

First sprint:
1. inventory every public DARK TRACE Short and establish a same-age baseline where data exists;
2. inspect the channel's current public footprint and classify every upload by topic, hook and format;
3. scan global outliers across all four content lanes, not only a handful of familiar channels;
4. use 1of10's free 5-result search only as one bounded input; broaden with public YouTube discovery and other free sources;
5. select a balanced research set: global 1M+/10M+/50M+ cases plus 5x/10x/25x channel-relative outliers;
6. inspect actual video openings for the best candidates;
7. identify replicated mechanisms and produce three original DARK TRACE openings;
8. recommend one next candidate and state why it has the strongest evidence.

The first sprint must report actual coverage and limits. If 30–50 fully inspected videos cannot be completed reliably in 24 hours, report the actual count; do not pad the sample.

## 8. Tomorrow's deliverable and limits

The next-day deliverable is an evidence-backed diagnosis, global outlier shortlist and production-ready original hook/script candidate. More views tomorrow are an objective, not a guaranteed outcome. Publishing still requires the owner's explicit approval of the exact asset and timing.

The system cannot infer private competitor retention, CTR, demographics or revenue from public pages. It must not pretend to. It can identify public scale, outlier ratios, dated momentum when snapshots exist, cross-channel replication and observable creative structure.

## 9. Cost, privacy, rights and owner gates

- 0 EUR critical path. No paid plans, credits, trials, autopay or paid fallback.
- No new accounts/services or card entry without explicit approval.
- No API project/app/credential/OAuth permission changes without approval.
- No scraping behind login, bypassing rate limits, extracting private analytics or using unauthorized downloaders.
- No fake engagement, engagement pods, spam, misleading claims or copied content.
- No raw viewer personal data, tokens, cookies or secrets in Git.
- No merge, deployment, migration, publication, deletion, or strategy change from this proposal.
- The owner retains final approval over every publication and all gated changes.

## 10. Acceptance criteria

The system is ready for pilot when:
- it can inventory all DARK TRACE public uploads and report coverage;
- it can scan multiple global markets/languages and multiple creator-size tiers;
- every candidate has URL, source, capture time, age and available public metrics;
- global-scale and channel-relative signals remain separate;
- outlier calculations use a robust channel baseline and disclose sample size;
- momentum is calculated only from dated snapshots;
- video hooks/visuals are marked inspected only after actual inspection;
- recurring mechanisms are supported by independent channels;
- reports include confidence, missing data and source failures;
- it produces original, fact-checked DARK TRACE concepts without copying;
- no paid or owner-gated action has occurred.

## 11. Current implementation boundary

This is a design/engineering proposal in a draft branch. It does not claim that a YouTube Analytics account is already connected or that a full global scan has already run. The public YouTube Data API requires an authorized project/API key for automated collection; creating or changing credentials is owner-gated. Until that is available, the system must use lawful public discovery surfaces and clearly report coverage limitations rather than claiming exhaustive global coverage.
