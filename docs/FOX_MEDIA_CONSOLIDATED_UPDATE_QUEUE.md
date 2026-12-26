# FOX MEDIA — Consolidated Update Queue
## Execution specification for Claude
**Repository:** `Vetal9001/Vetal`  
**Base branch:** `master`  
**Specification date:** 2026-12-20  
**Execution budget:** 0 EUR  
**Owner approval:** Required for merges, deployments, paid resources, and production publication.

> This document is an actionable project backlog. Claude should read this file before making changes, audit the current repository, then implement the work in small isolated branches/PRs. Do not treat this specification as proof that any task is already implemented.

---

## 1. Mandatory operating rules

1. Never merge a PR, deploy to production, publish content, or change production credentials without explicit owner approval.
2. Do not purchase subscriptions, credits, API access, GPU time, or paid infrastructure. Budget remains **0 EUR** unless the owner explicitly changes it.
3. Do not expose secrets, tokens, private channel identifiers, personal data, or voice recordings in commits, logs, test fixtures, issues, or reports.
4. Preserve working modules. Make changes in isolated branches with regression tests and rollback instructions.
5. Every status must be evidence-based:
   - `IMPLEMENTED`
   - `TESTED_IN_EMULATION`
   - `TESTED_IN_ISOLATED_LIVE_ENVIRONMENT`
   - `DEPLOYED`
   - `VERIFIED_IN_PRODUCTION`
   - `BLOCKED`
   Unknown states must be reported as `UNKNOWN`, never PASS.
6. Use `PASS`, `REVISION`, `FAIL`, `UNKNOWN`, and `QUARANTINED` as explicit gate outcomes. A score cannot replace factual, legal, technical, or operational checks.
7. Do not claim that content will enter recommendations or go viral. Evaluate potential, not guaranteed outcomes.
8. Keep FOX MEDIA, DARK TRACE, NOCT, and the owner's stage identity “Лис” as distinct entities.
9. Preserve native adaptation for YouTube Shorts, TikTok, and Instagram Reels; do not simply repost identical edits with different captions.
10. No production auto-publication until end-to-end acceptance gates pass and the owner explicitly authorizes release.

---

## 2. First action: read-only repository baseline audit

Before editing code, inspect:
- `master`;
- `claude/project-thread-ttifrv`;
- `claude/project-thread-lom67q`;
- `claude/project-thread-6iyoas`;
- `claude/project-thread-t520r4`;
- `fox-image-mcp`;
- all open PRs, especially PR #1 and PR #2;
- commit history, workflows, tests, deployment configuration, and project documentation.

Create `docs/FOX_MEDIA_BASELINE_AUDIT.md` containing:
- branch and commit map;
- subsystem-to-branch map;
- merged vs unmerged work;
- backup vs active code distinctions;
- current CI status and available test evidence;
- deployed vs not deployed status;
- known defects and inconsistencies;
- exact next steps and blockers.

Do not infer production readiness from a README, PR description, passing unit tests, or the existence of a backup directory.

### 2.1 NOCT Desk version/release reconciliation

PR #2 has apparent metadata drift: PR title references v0.1.4 while branch files indicate v0.1.5; its description and test evidence also need reconciliation with R1–R4 changes.

Verify actual code, package metadata, changelog, test files, and commit SHA. Then align:
- release/version number;
- PR title and description;
- changelog;
- R1–R4 findings;
- test counts and commands;
- known limitations;
- deployment status.

Do not change a test result to PASS merely to make metadata consistent. Do not merge PR #2 as part of this task.

### 2.2 FM-AUDIT-EXPORT PR #1

Review the implementation, security checks, synthetic test evidence, and stated independent-audit requirement. Document whether it is safe to use, what remains unverified, and whether it can be used to export audit packages without exposing secrets or personal data.

Do not merge PR #1 without owner approval.

---

## 3. NOCT Desk: isolated live verification

Build a safe, isolated test environment for the Cloudflare Worker and D1 integration:
- separate test Worker;
- separate test D1 database;
- separate test Telegram bot/channel only if credentials are safely supplied;
- synthetic test records;
- no production secrets in test fixtures;
- no production publication.

Test at minimum:
- concurrent cron execution;
- duplicate publication prevention;
- stale outbox rows;
- current-version enforcement;
- UNKNOWN delivery recovery;
- late Telegram success and refusal;
- audit transaction failure;
- D1 transaction atomicity;
- retry/backoff behaviour;
- Worker interruption and recovery;
- prevention of a second send when delivery status is uncertain.

Record exact commands, environment type, results, timestamps, and sanitized evidence. Clearly separate mocked/emulated tests from real isolated integration tests.

**Acceptance gate:** NOCT Desk is not “fully verified” until the isolated live integration tests pass. Production deployment remains owner-gated.

---

## 4. FOX CHARACTER ENGINE — NOCT

Create a dedicated subsystem under `character/NOCT/`.

### 4.1 Character Bible

Create `character/NOCT/CHARACTER_BIBLE.md` covering:
1. silhouette and body proportions;
2. face, muzzle, ears, eyes;
3. primary/secondary palette and distinctive markings;
4. clothing and investigator accessories;
5. facial expressions;
6. body language, gestures, gait, and movement;
7. front/side/back turnaround;
8. pose and emotion library;
9. materials, lighting, and shadows;
10. scene interaction rules;
11. visual consistency constraints;
12. reference/version approval history.

### 4.2 Approved identity and art direction

- Character name: **NOCT**.
- Original anthropomorphic fox investigator, walking upright.
- Tall, lean athletic silhouette (human proportion reference approximately 193 cm / 73 kg).
- Intelligent, modern, mysterious, composed, restrained, and confident.
- Premium Dark Graphic Novel / premium illustrated graphic-novel aesthetic.
- INK NOIR — RED ACCENT.
- Premium drawn illustration, not realistic 3D and not childish cartoon styling.
- Previously approved texture direction T1 VELVET as base and T2 PLUSH for close-ups must be interpreted within the illustrated art direction; avoid a toy/plush appearance.
- NOCT participates in the story, interacts with objects and the environment, and may address the viewer. He must not be a static narrator pasted over backgrounds.

Maintain consistency in muzzle, eyes, ears, proportions, silhouette, markings, outfit, palette, and movement language. Concept images are not final references until explicitly approved by the owner.

### 4.3 Consistency test pack

Prepare views:
- front, side, back;
- close-up, medium, full body;
- neutral, focused, suspicious, surprised, concerned;
- walking, investigating, handling evidence, interacting with the environment;
- varied lighting and camera angles.

Create a comparison/checklist workflow. Record which properties are stable and which need correction. Do not claim automated identity consistency unless a repeatable test demonstrates it.

**Deliverables:** Character Bible, approved reference-pack structure, test checklist, and sample scenes. Do not invent or finalize unapproved design details.

---

## 5. FOX VOICE ENGINE

Keep the existing Kokoro-82M / `am_fenrir` path as the current baseline until a replacement is proven better and licensed for the intended use.

Create an isolated experimental voice-cloning track.

### 5.1 Model and licensing research

Evaluate:
- Qwen3-TTS 0.6B Base;
- VoxCPM2 as a reserve candidate.

For each, verify from authoritative sources:
- code and model-weight licences separately;
- commercial-use permissions;
- restrictions and attribution;
- model/runtime requirements;
- CPU/GPU requirements;
- actual free-tier availability;
- audio retention, deletion, privacy, and security conditions of any hosted provider.

Do not assume that open-source weights mean free hosted inference. Do not upload the owner's voice to an unreviewed provider or public demo.

### 5.2 Owner voice capture protocol

Prepare an iPhone recording guide for clean speech:
- quiet room and stable microphone distance;
- no music, effects, or artificial pitch processing;
- natural voice;
- varied sentence lengths and pauses;
- calm, suspenseful, curious, and emphatic delivery;
- English phonetic coverage.

The owner has consented to exploring a clone of their own voice, but source recordings have not yet been supplied. Do not request or upload recordings until a safe processing route has been reviewed and explained.

### 5.3 Voice quality and alignment

Implement/test:
- pronunciation lexicon;
- English pronunciation test phrases;
- pacing and pause control;
- emotion/style control where supported;
- audio cleanup;
- voice consistency comparison;
- actual speech-to-caption alignment;
- intelligibility and artefact checks.

Keep the baseline voice available as rollback/fallback. Clearly label synthetic tests vs tests using the owner's voice.

**Deliverable:** documented model comparison, licensing decision, safe capture protocol, and reproducible voice test report.

---

## 6. FOX VISUAL & EDITING ENGINE

Audit and reconcile:
- `fox_render.py`;
- `fox_ink_render.py`;
- `fox_voice.py`;
- `fox_qc.py`;
- `ink.py`;
- `fm001_scenes.py`;
- relevant scripts, assets, and setup instructions.

### 6.1 Canonical renderer decision

The existing renderers appear to use different approaches to subtitle timing. Verify this in code and tests. Select one canonical production path, or document clearly separated use cases.

Requirements:
- captions align with the actual final audio;
- estimated timings are never described as exact;
- scene boundaries follow the final narration timeline;
- rendering is deterministic and reproducible;
- preserve rollback to the prior renderer.

### 6.2 Scene engine

Support story-driven:
- NOCT movement and acting;
- interaction with objects and evidence;
- camera movement and parallax;
- environmental animation;
- lighting changes;
- dynamic transitions;
- sound cues;
- meaningful visual progression.

A single verified research/story package should be convertible into a coherent multi-scene production.

### 6.3 Export standard

Target:
- vertical 9:16;
- minimum 1080×1920;
- H.264;
- 12–20 Mbps;
- AAC 48 kHz;
- target 60 FPS.

30 FPS is permitted only after explicit owner approval. Do not fake 60 FPS by duplicating frames or interpolation artefacts.

### 6.4 Extend technical QC

Review existing QC implementation and add reliable checks for:
- blank/black frames;
- frozen and duplicate frames;
- irregular frame intervals and dropped-frame symptoms;
- actual unique-frame ratio;
- audio clipping and loudness;
- true peak;
- A/V duration and sync;
- subtitle timing and safe areas;
- missing/corrupt assets;
- unintended black gaps or silence;
- codec, resolution, bitrate, sample rate, and frame rate.

QC must inspect the exported media, not only project settings. Handle missing streams and parser failures safely; a crashed QC tool is not PASS.

**Deliverables:** documented canonical renderer, regression tests, sample output, and machine-readable QC report.

---

## 7. FOX MEDIA 2.0 — approved implementation order

Implement these systems in the exact priority order below.

### 7.1 FOX WATCHDOG — priority 1

Monitor:
- GitHub commits and PRs;
- CI/build/test outcomes;
- rendering failures;
- QC results;
- missing assets;
- broken integrations;
- publication state;
- unresolved errors.

Use explicit states:
- PASS;
- REVISION;
- FAIL;
- UNKNOWN;
- QUARANTINED.

Critical FAIL or UNKNOWN blocks publication. Store evidence, timestamps, affected component, and recovery recommendation. Avoid leaking secrets in logs or reports.

### 7.2 FOX TREND RADAR — priority 2

Research DARK TRACE topics:
- mysteries;
- documented real events;
- unusual facts;
- human psychology;
- relevant current topics.

Every candidate topic must contain:
- source links and publication dates;
- fact-check notes and confidence;
- distinction between fact, theory, and speculation;
- legal/copyright/sensitivity risks;
- audience relevance;
- saturation/competition assessment;
- original narrative angle.

Never fabricate sources, evidence, quotations, or events. Do not present speculation as established fact.

### 7.3 FOX PRODUCTION LINE — priority 3

Workflow:
Research → Fact Verification → Script → Visual Plan → NOCT Integration → Voice → Rendering → QC → Platform Adaptation → Publication Queue.

Create distinct native versions for:
- YouTube Shorts;
- TikTok;
- Instagram Reels.

Adapt hook, pacing, narrative structure, edit, captions, duration, and call to action. Do not merely change the caption or crop the same export. Maintain factual accuracy, rights compliance, and DARK TRACE identity.

Publication must remain gated until all end-to-end checks pass and the owner authorizes release.

### 7.4 FOX PERFORMANCE LAB — deferred

Do not activate until the first real publications and usable platform analytics exist.

Then analyse:
- retention and average view duration;
- completion rate;
- engagement;
- subscriber conversion;
- topic performance;
- opening-hook effectiveness.

Use actual platform analytics only. Never invent or simulate channel performance.

### 7.5 FOX MEMORY

Remains excluded/deferred by owner decision. Do not implement or add it to the roadmap unless the owner explicitly reopens the decision.

---

## 8. Weekly visual progress report

Create a weekly report showing actual before/after system progress:
- previous vs current state;
- completed capabilities;
- new commits and PRs;
- test evidence;
- quality changes;
- unresolved blockers;
- resource consumption;
- next priorities.

Every claimed improvement must link to a commit, test result, artefact, or other verifiable evidence. No decorative percentages or unsupported progress claims.

---

## 9. Cost and infrastructure constraints

Budget is 0 EUR. Prefer:
- GitHub and available free quotas;
- free Cloudflare resources;
- open-source software;
- genuinely free cloud resources where available.

Check current quotas and limits before relying on them. GitHub Actions does not imply GPU access. Distinguish:
- technically possible;
- available on the free tier;
- tested;
- operationally reliable.

No paid trial, hidden credit, auto-renewal, or payment method use without explicit owner approval.

---

## 10. PR and acceptance strategy

Use small, reviewable PRs in this order:

1. Repository baseline audit and release metadata reconciliation.
2. NOCT Desk isolated D1/Telegram test harness and independent verification.
3. NOCT Character Bible and consistency test pack.
4. Voice Engine research, safety review, and isolated prototype.
5. Canonical rendering path and extended QC.
6. FOX WATCHDOG.
7. FOX TREND RADAR.
8. FOX PRODUCTION LINE.
9. FOX PERFORMANCE LAB only after real channel analytics exist.

For every PR provide:
- objective and scope;
- changed files;
- commit SHA;
- exact test commands;
- actual test output;
- test environment;
- known limitations;
- security/privacy review;
- cost statement;
- rollback instructions;
- status of each acceptance gate.

Do not combine unrelated subsystems into one large PR. Do not merge or deploy automatically.

---

## 11. Claude's immediate execution instructions

**Start now with a read-only audit. Do not begin by rewriting code.**

Return a concise but evidence-backed report with:
1. implemented items;
2. partially implemented items;
3. missing items;
4. broken or inconsistent items;
5. tasks that must be completed before new work;
6. proposed PR sequence and exact file scopes;
7. free-tier/infrastructure blockers;
8. risks requiring owner decisions.

Then implement only the first safe, non-production phase: repository baseline documentation and release-integrity corrections, in a dedicated PR. Do not merge it.

After that, proceed sequentially through the backlog, opening separate PRs and reporting evidence. Stop whenever owner approval, credentials, voice recordings, paid resources, or production access are required.

**Definition of success:** a measurable, reliable FOX MEDIA ecosystem—not a set of disconnected prototypes or documentation-only claims.


---

## 12. FOX TECHNICAL MANAGER (FOX TM)

Add **FOX TECHNICAL MANAGER** as the cross-agent operational supervisor. Its full role contract, authority boundaries, recovery policy, status model, owner escalation format, reporting rules, and acceptance tests are specified in `docs/FOX_TECHNICAL_MANAGER_SPEC.md`.

FOX TM must supervise agents and technical subsystems using verifiable evidence (task state, commits/PRs, CI, logs, test output, artefacts, and timestamps). It may autonomously resolve only low-risk, reversible Class A faults within the approved 0 EUR budget. Material architectural ambiguity, production/security/data changes, paid resources, legal/copyright/privacy concerns, and all irreversible or owner-reserved actions must be escalated to the owner with a concise recommendation and a direct question.

Implement FOX TM incrementally: read-only supervisor first, then an allowlisted Class A recovery mechanism, then owner escalation, tests, and agent integrations. Do not claim continuous monitoring until a real scheduler/event source is connected and tested. Do not merge, deploy, publish, or change production without separate owner approval.

Acceptance tests are defined in `docs/FOX_TECHNICAL_MANAGER_SPEC.md` Section 11.
