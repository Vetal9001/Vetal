# FOX MEDIA — VIRAL DNA & MEDIA INTELLIGENCE
**Status:** DRAFT / proposal for owner review  
**Created:** 2026-12-27  
**Scope:** DARK TRACE YouTube Shorts first; no publication or production-pipeline changes  
**Cost policy:** 0 EUR. No paid plans, credits, trials, autopay, new accounts, or external services without owner approval.

## 1. Objective

Build an evidence-led research and diagnosis layer that answers four separate questions:

1. What is happening to DARK TRACE's own distribution and audience?
2. At what point do our videos lose viewers, and what measurable signals distinguish stronger openings?
3. Which public videos in the adjacent niche are genuine outliers relative to their own channel baselines?
4. Which transferable creative mechanisms can be adapted into original DARK TRACE scripts and tested?

A higher view count tomorrow is a goal, not a controllable or guaranteed outcome. The system must never promise virality or claim causation from views alone.

## 2. Tool decision: replace vidIQ as the primary analysis surface

### First-party source for our own channel
**YouTube Studio / YouTube Insights + Advanced Mode** is the source of truth for channel-owned metrics. Use:
- Channel and video reports, date-range comparisons, format filters and exportable expanded reports.
- Engaged views, watch time, average view duration, average percentage viewed, retention/key moments, subscribers gained/lost, traffic sources and audience cohorts where available.
- Trends tab and audience reports ("what your audience watches" / "channels your audience watches") as topic and competitor discovery signals.

Important constraints:
- Some reports and metrics are limited by traffic thresholds and may not be available in the mobile app.
- Audience retention can take 1–2 days to process.
- Shorts-specific "viewed vs swiped away" and near-real-time data must be checked in Studio; do not assume every metric is exposed by the Analytics API.
- Public competitor data cannot reveal another creator's private retention, impressions CTR, demographics or revenue.

### Public competitor/outlier research candidates
These are discovery layers, not replacements for Studio:
- **YouTube native search, Shorts feed, Trends and audience-watch reports:** zero-cost baseline; manual observation, but directly connected to platform demand.
- **ViewStats:** candidate for public outlier discovery, channel/video comparisons and thumbnail history. Free-tier limits must be verified before relying on it; paid tiers are prohibited without approval.
- **1of10:** candidate for channel-relative outlier detection and tracking breakout videos. Treat all access/credit limits and pricing as unverified until checked in-product; no subscription or trial activation.
- **Social Blade:** free public historical channel trajectory and daily snapshots; weak for per-video creative diagnosis.
- **TubeBuddy:** not selected as a primary scanner; it is more useful for channel workflow/metadata and does not replace first-party retention analysis.

No external tool is allowed to become a mandatory dependency. If a candidate requires payment, card entry, a new account, or an account permission change, stop and request owner approval.

## 3. Recommended architecture

### Layer A — Owned-channel telemetry (authoritative)
Source order:
1. YouTube Studio / YouTube Insights.
2. YouTube Analytics API only if a suitable existing Google Cloud/API project and owner-authorized OAuth path are already available at zero cost. Do not create a project, register an app, add credentials, or change permissions without approval.
3. CSV exports from Advanced Mode as a fallback ingestion format.

Store normalized, dated snapshots in the repository as data artifacts only when safe and approved. Do not commit OAuth tokens, cookies, API keys, personal viewer data, or raw comment author identifiers.

### Layer B — Public niche scanner
Collect a bounded sample of public Shorts for:
- mysteries / unexplained events;
- real unusual events / historical cases;
- human psychology / unsettling behavior;
- disappearance / last-known-message / unexplained evidence formats.

For every candidate record:
- canonical public URL and channel;
- title, publish date, duration, current public views, likes/comments if exposed;
- views-per-hour observations with timestamps when available;
- channel baseline and outlier ratio, with sample size;
- language and format confirmation;
- visible opening text/scene only after watching the actual video;
- capture date and source.

Never label a clip viral solely from lifetime views. Prioritize channel-relative outliers and comparable Shorts age windows.

### Layer C — VIRAL DNA coding
Annotate each watched candidate:
- first spoken line / first on-screen text;
- first-frame visual and first meaningful movement;
- opening mechanism: contradiction, specific anomaly, direct question, stakes, countdown, last-known event, impossible detail, etc.;
- information density and shot/scene changes;
- first reveal and payoff;
- unresolved question / comment prompt;
- factual credibility and source quality;
- production complexity and rights constraints.

Separate **observed fact** (what the video actually shows/says) from **hypothesis** (why it may have worked).

### Layer D — Original adaptation and controlled tests
For each selected mechanism:
- generate 3 distinct original hooks;
- preserve the factual promise and evidence limits;
- change wording, examples, sequence, visuals and payoff;
- no copying scripts, distinctive phrases, footage, music, or creator identity;
- select one hook based on audience fit, curiosity gap, factual accuracy, clarity and producibility;
- run one meaningful variable test at a time where sample size permits.

## 4. DARK TRACE diagnosis scorecard

For each Short, capture the same-age checkpoints (e.g. 1h, 6h, 24h, 48h, 7d when available):
- views and engaged views;
- viewed vs swiped away (Studio metric, if available);
- average view duration and average percentage viewed;
- retention curve and first major drop-off;
- likes, comments, shares and subscribers gained per 1,000 engaged views;
- traffic source mix;
- new vs returning/casual/regular audience where available.

Compare videos by format and age, not lifetime totals alone. Small samples are marked **low confidence**. Do not infer the cause of low reach from views alone: separate distribution opportunity, opening performance, retention, satisfaction/engagement and topic demand.

## 5. Initial research sprint (first 24 hours)

1. Establish the latest baseline for every published DARK TRACE Short using the most recent comparable Studio window.
2. Rank the channel's own videos by views at the same age and by engaged-view/retention indicators, not just lifetime views.
3. Select 30–50 public niche Shorts as a research sample, split across the four topic lanes above; remove duplicates and unrelated mega-channel examples.
4. Identify at least 5 recurring hook mechanisms only if they appear in multiple independent channels; otherwise label them isolated examples.
5. Produce a short evidence table: source, observed hook, observed opening visual, outlier evidence, adaptation hypothesis, confidence.
6. Build 3 original openings for the next eligible DARK TRACE story and choose the strongest truthful one.
7. Do not publish, replace, delete, or schedule any video. Owner approval remains mandatory.

## 6. Tomorrow's practical target

The deliverable for the next day is a better-prepared release candidate and a measurable diagnosis, not a promised view count. Before any release:
- script and hook pass factual review;
- opening communicates a concrete anomaly or stake immediately;
- first visual reinforces the spoken hook rather than illustrating generic atmosphere;
- no slow logo/title preamble;
- visual change or meaningful action supports the next information beat;
- final payoff resolves the opening promise or clearly marks uncertainty;
- export passes existing DARK TRACE technical standards (9:16, 1080x1920+, 60 fps target, H.264, audio QC).

Publishing remains blocked until the owner explicitly approves the exact asset and timing.

## 7. Data integrity and safety gates

- No scraping behind login, bypassing rate limits, extracting private analytics, or using unauthorized downloaders.
- No fake engagement, engagement pods, spam comments, misleading claims, or copied content.
- No paid fallback, trial, credit purchase, new service/account, or automatic billing.
- No API project/app/credential/OAuth permission changes without owner approval.
- No merge, deployment, migration, publication, deletion, or strategy change from this proposal.
- Record missing metrics as missing; never fabricate retention, swipe rate, VPH history, or audience demographics.

## 8. Acceptance criteria

VIRAL DNA is ready for a pilot when:
- the channel baseline can be compared at equal video age;
- each public candidate has a valid URL, capture date, format and source;
- outlier status is supported by channel-relative evidence, not raw views alone;
- moving-image details come from an actual watch, not a title or thumbnail;
- at least 5 recurring mechanisms have independent supporting examples, or the report honestly says evidence is insufficient;
- each adaptation is original, fact-checked and traceable to its evidence;
- no paid or owner-gated action has occurred.

## 9. Current limitations

This proposal does not claim that a YouTube account is currently connected to an analytics connector. No direct channel telemetry has been pulled in this change. The first-party data connection/CSV availability and the free-tier limits of public research tools remain to be verified before choosing an implementation dependency.
