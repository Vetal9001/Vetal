# FOX MEDIA — ONE-DAY EXECUTION SPRINT
**Execution window:** 2026-12-21, 11:00 Europe/Prague onward  
**Deadline:** deliver a verified launch-ready state or first production batch within one working day.  
**Budget:** 0 EUR.  
**Status:** READY FOR OWNER/CLAUDE PICKUP — do not start before the owner begins the session.

## Mission
Move FOX MEDIA from planning into verified production. Avoid spending the available Claude context on repeated summaries, broad redesigns, or duplicate documentation. Prioritize working code, tests, real exports, and a first content batch.

Success by the end of the sprint means either:
- **A — launch-ready:** critical pipeline components pass verification, the production workflow is reproducible, and a first batch is prepared for release the next day; or
- **B — production underway:** a first batch of quality-controlled content and platform-specific publishing packages exists.

Do not finish with a plan-only report if implementation or content production can safely proceed.

## Context and existing work
Repository: `Vetal9001/Vetal`
- PR #3: architecture, FOX TECHNICAL MANAGER, consolidated update queue.
- PR #4: export QC hardening and unit tests.
- Check actual PR diffs, commits, CI runs and current repository state before changing anything. Treat claims in PR descriptions as unverified until independently checked.
- PR #3 and PR #4 are separate and must not be duplicated or silently combined.
- Do not assume Issue #5 exists; verify it before referencing it.

## Context-efficiency rules
1. Inspect relevant project state once, using targeted reads.
2. Do not repeat project history or reread unchanged files.
3. Do not recreate existing docs, agents, tests, or features.
4. Batch related implementation changes into coherent commits.
5. Spend tokens on implementation, debugging, tests, factual/legal checks and content quality—not repeated explanations.
6. If context/usage is running low, commit progress and leave a concise continuation note: completed work, exact branch/commit, tests run, blockers, next action.
7. Do not sacrifice quality or test coverage to save tokens.

## Execution priorities

### P0 — production readiness
- Verify render, export, QC, error handling and repeatability.
- Fix critical blockers first.
- Validate dependencies and free-tool availability.
- Distinguish UNKNOWN from PASS; fail closed when required measurements or evidence are missing.
- Run real tests and record exact commands/results.
- A code/unit-test pass is not proof that a rendered video passes QC.

### P1 — FOX TECHNICAL MANAGER and FOX WATCHDOG
- Verify task state, evidence, CI/test results, logs and artefacts.
- Prevent false PASS and stale/conflicting statuses.
- Implement only safe, reversible Class A recovery where explicitly permitted.
- Escalate spending, credentials, security, destructive data changes, production changes, publication, merges, deployments, legal/privacy/copyright/safety risks, and material brand/voice decisions.
- Never claim continuous monitoring unless a real scheduler/event source is connected and tested.

### P2 — FOX TREND RADAR
- Prepare a practical topic discovery and validation path for DARK TRACE.
- Assess relevance, source quality, saturation and production feasibility.
- Do not present unverified claims as documented facts.

### P3 — FOX PRODUCTION LINE
- Verify and improve the pipeline: research → script → fact-check → narration → visual scenes → edit/render → QC → platform packages.
- Use NOCT as the recurring character.
- Preserve the approved INK NOIR — RED ACCENT visual identity.
- Prioritize dynamic illustrated scenes and character/environment interaction.
- FOX PERFORMANCE LAB remains deferred until real publications and usable channel analytics exist.
- FOX MEMORY remains excluded/deferred.

## First content batch — required deliverable where feasible
Prepare a small, high-quality first batch for:
- YouTube Shorts;
- TikTok;
- Instagram Reels;
- Telegram posts.

Adapt content natively for each platform. Do not merely repost the same video with a changed caption or crop. Keep one verified underlying story where useful, but adapt hook, narrative structure, pacing, length, captions, CTA and visual treatment to each destination.

DARK TRACE video requirements:
- English-language scripts and natural-sounding narration;
- original scripts and documented, verifiable facts;
- strong opening hook and no dead air/stutter;
- original or properly licensed visuals;
- NOCT integrated into the story, not used as a static decorative narrator;
- quality over volume.

Prepare for each destination: final asset or clearly identified draft, title/caption, description, relevant hashtags, CTA, cover where applicable, suggested posting window, QC status and rights/fact-check status.

## Technical and quality gates
Preserve approved target:
- vertical 9:16;
- at least 1080×1920;
- H.264;
- target bitrate 12–20 Mbps;
- AAC 48 kHz;
- target 60 FPS. 30 FPS requires explicit owner approval.

Minimum editorial quality score: 85/100. Technical QC must PASS. No material factual, legal, privacy or copyright issues.

Do not call a video complete based only on a script, storyboard, source code, or unit tests. Where a real rendered file can be produced, inspect the actual export and report the evidence. If no real render can be produced, state the precise blocker and do not claim end-to-end PASS.

## Distribution and owner approval
- Check which social accounts and integrations are actually connected.
- Prepare all content and publishing metadata in advance.
- Never simulate a post or claim publication without a confirmed platform result.
- Publication requires separate explicit owner approval.
- PR merge and production deployment also require separate explicit owner approval.
- Do not wait for owner approval for routine, safe, reversible development and tests within this task's scope.

## Hard constraints
- Budget 0 EUR: no paid APIs, subscriptions, credits, auto-renewals or spending.
- Do not upload personal voice recordings to unreviewed services.
- Do not expose secrets/tokens.
- Do not delete important data or make irreversible changes.
- Preserve approved brand and NOCT decisions.
- No merge, production deployment or publication without separate approval.
- If a free service is unavailable, stop repeated futile attempts; find a genuinely available free route or document the exact blocker.

## Working protocol
1. Inspect PR #3, PR #4, repository state and CI.
2. Record a concise baseline and identify only real blockers.
3. Implement P0 fixes in a focused branch/PR.
4. Run relevant unit/integration tests and record evidence.
5. Verify the production path and real export if feasible.
6. Produce the first content batch and platform-specific packages.
7. Leave a concise handoff and next actions.

Use separate focused branches/PRs. Do not merge them.

## End-of-sprint report
Report only verifiable outcomes:
1. Implemented changes with branch, commit and PR links.
2. Exact tests/commands and pass/fail results.
3. What was checked on a real rendered export.
4. Working, degraded, blocked and unknown components.
5. Number of actual video assets and publication packages prepared.
6. Platform-specific readiness for YouTube, TikTok, Instagram and Telegram.
7. What was actually published (only with confirmed evidence).
8. Remaining blockers, cost (must remain 0 EUR), and the next concrete action.

**Definition of success:** by the end of the one-day sprint, FOX MEDIA is either demonstrably ready to launch the following day or has already produced its first QC-checked content batch. The objective is execution, not another planning document.
