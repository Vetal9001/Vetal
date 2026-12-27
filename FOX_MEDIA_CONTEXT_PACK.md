# FOX MEDIA — Canonical Context Pack
**Snapshot:** 2026-12-26  
**Repository:** https://github.com/Vetal9001/Vetal  
**Purpose:** Single handoff context for ChatGPT, Claude and project contributors. This file is a governance and status index, not proof that every described feature is deployed.

## 1. Source-of-truth hierarchy
1. Owner's latest explicit decisions in conversation.
2. Verified production state and immutable evidence (live deployment, real account checks, exact CI run/commit).
3. Current default-branch files and merged code.
4. Open PRs and branch documents — proposals/drafts only unless independently verified.
5. Historical reports and assistant summaries — useful leads, never current proof.

When sources conflict, do not silently choose a convenient value. Mark CONFLICT / UNKNOWN, preserve both claims and seek primary evidence. Date every operational status. Never present PR claims as independent verification.

## 2. Owner authority and hard constraints
- Owner has final authority over spending, accounts/access, credentials, legal/IP risk, strategy/brand changes, publication, merge, deployment, migrations, production changes and destructive actions.
- Explicit approval is required before any of those actions. Approval for one action does not authorize adjacent actions.
- Budget: **0 EUR**. No paid API, credits, subscriptions, trials, automatic renewal, billable overage, paid fallback or unapproved third-party processing.
- iPhone-only owner workflow. Automate routine work where safe; do not make the owner perform routine tests or technical investigation. Ask only for necessary access, a genuine owner decision or an external blocker.
- Never expose or request secrets in chat. Use official secret stores. Never infer that a token is valid merely because it was added.
- Do not claim a test, publication, connection, merge, deployment or memory update unless the relevant operation actually succeeded and evidence exists.
- Distinguish: PROPOSED / IMPLEMENTED / CI-TESTED / LOCALLY-TESTED / REAL-SERVICE-TESTED / DEPLOYED / VERIFIED-IN-PRODUCTION. Missing evidence = UNKNOWN, not PASS.
- Routine reversible work and documentation can proceed in isolated branches. No merge/deploy/publish/production migration without separate explicit owner approval.
- Keep reports compact: verdict, verified evidence, blockers, exact corrective action, next step.

## 2A. FOX RESOURCE CONTROL — owner-approved autonomy
- Operating objective: autonomous routine production and cost control inside the owner's explicit permission boundaries; preserve established output quality.
- Budget ceiling remains **0 EUR**. No paid credits, paid APIs, trials, subscriptions, billable overage, automatic renewal or paid fallback.
- Routine reversible work may proceed in an isolated branch: inspect, diagnose, run targeted free tests, make a focused fix, and report evidence.
- Owner-only gates remain: spending, account/service creation or connection, credentials, external asset transfer, publication, strategy/brand changes, deletion, merge, deployment, migration and production changes.
- Execute bounded batches. Reuse exact prior evidence when commit and inputs are unchanged. Inspect diffs and run targeted tests before broader suites; do not repeat unrelated audits.
- Do not launch parallel agents or repeated Cowork sessions for deterministic repository tasks. Stop after one focused repair cycle if the same failure persists.
- Separate project-controlled resource eligibility from AI-platform quota consumption. ROBOCOP's quota forecasts are only as current as supplied snapshots; no live Claude/Cowork quota meter or hard platform quota gate is established by this repository. Mark platform quota state UNKNOWN unless a supported live source is connected.
- Never sacrifice DARK TRACE / NOCT quality standards to reduce cost. Optimize orchestration, context loading, retries and redundant work first.
- Every resource-selection decision must fail closed on unknown billing, payment-method requirements, trial-credit dependence, overage risk, missing commercial-use/automation rights or missing owner authorization.
- Cost-control acceptance: zero paid actions; zero unauthorized side effects; no duplicate unchanged audit; targeted tests pass; actual exported media still receives the existing full technical and visual QC.

## 3. Organization and brands
- **FOX MEDIA** — parent operation.
- **DARK TRACE** — first channel; English-first faceless mystery/documentary content about mysteries, documented real events, unusual facts and human psychology.
- **NOCT** — fictional recurring fox investigator/guide within DARK TRACE.
- **Лис** — owner's separate stage identity; never use as a synonym for FOX MEDIA, DARK TRACE or NOCT.
- Telegram **NOCT** is the intended funnel/community destination. Platform-native adaptations are required; do not describe simple reposts/crops as native adaptations.

## 4. Editorial and production standards
- Factual integrity first. Maintain a claim ledger; distinguish FACT / HYPOTHESIS / DISPUTED / RECONSTRUCTION. Never invent evidence, dialogue or thoughts for real people.
- English is the default master language for DARK TRACE. Russian may be a source language and may be an output when requested. Other languages require natural localization, not literal translation.
- Vertical 9:16, minimum 1080×1920, H.264, 12–20 Mbps, AAC 48 kHz, target 60 FPS. 30 FPS only with explicit owner approval.
- Quality before volume. Inspect an actual exported MP4; scripts, storyboards, code and unit tests do not prove export quality.
- No publication without owner approval. Do not promise virality.
- Roadmap remains: **FOX WATCHDOG → FOX TREND RADAR → FOX PRODUCTION LINE → FOX PERFORMANCE LAB**, with Performance Lab only after real publications and usable analytics.
- **FOX MEMORY is excluded/deferred.** Do not create a separate persistent memory service or duplicate always-loaded memory system.

## 5. NOCT — current owner-approved canon
This section supersedes conflicting older wording in legacy design docs and prompts.
- Name: **NOCT**. Retire obsolete active labels: DT-01, THE OBSERVER, ASH, VESPER.
- Original vulpine, upright bipedal investigator/guide; not a known character, cute mascot, childish cartoon or toy.
- Visual direction: INK NOIR / RED ACCENT; near-black/graphite/cold grey with restrained muted crimson; aged-paper eyes with crimson pupils; distinctive notch in the left ear.
- Approved material direction: T1 VELVET base; T2 PLUSH only for close-ups. Do not use T3 WILD INK.
- Current owner decision: **no clothing**. Do not reintroduce a scarf, outfit or costume from older drafts.
- Character acts within scenes: examines evidence, opens/turns/takes/points to objects, moves through environments; avoid static talking-head overlays.
- Presence: calm, cold, controlled, charismatic, precise; physical performance restrained and motivated by investigation.
- Approved recurring hand prop: finger-motority beads, about 17 cm, fishline between rounded ebonite plates, weighted ends; one end weight has a carved letter **L**. It may be visible without being manipulated in every scene.
- Do not add permanent anatomy, markings, costume, props or identity changes without owner approval.
- Do not copy the owner's face, clothing, room or voice into NOCT. A one-time owner reference clip is not ongoing permission to access cloud libraries.
- Legacy docs may still contain conflicting character descriptions; apply this canon and update legacy docs only in a separately reviewed change.

## 6. FOX COMPUTE / ROBOCOP
Goal: free, compliant, provider-agnostic orchestration for short jobs and media workflows.
- Architecture concepts: FOX CORE / FOX MESH / FOX GPU POOL / FOX WATCHDOG with ROBOCOP orchestration.
- Desired reliability: heartbeat, short jobs, checkpoint/resume where supported, persistent queue/state, leases, watchdog, resource eligibility checks, backup nodes and automatic failover.
- Never promise seamless resume where provider/job semantics do not support it.
- Fail closed: only providers with verified zero-cost terms, no payment method requirement, no overage, permitted automation and commercial-use rights may be considered. Candidate screening is not activation.
- No paid fallback, trial-credit reliance, terms bypass, credential exposure or unapproved external asset upload.

### Known evidence from PR #11 (2026-12-26; DRAFT)
- Compute Mesh CI: 68/68 tests PASS on one reported head; later update reports 84 tests PASS.
- Blender wrapper workflow SUCCESS.
- Public API smoke: 3/3 PASS (Eurostat, NASA Images API, Hugging Face dataset metadata); later provider-contract checks 8/8 PASS.
- Cloudflare model eligibility review identifies `@cf/zai-org/glm-4.7-flash` as listed on Workers Free; account-specific quota/billing remains unverified.
- Hugging Face public ZeroGPU smoke path described, but the Space itself is not yet created/deployed.
- **Not proven:** live provider inference, remote GPU execution, quota polling, remote worker protocol, distributed DB, live failover, production rendering. No production render or remote execution is claimed.
- PR #11 remains DRAFT; no merge or provider activation.

## 7. NOCT Desk / Telegram bot
- PR #13 reports NOCT Desk v0.2.0 live since 2026-12-22 with limited real-channel checks (avatar/title/description/service-line cleanup). Other panel actions were not all checked live.
- PR #18 is a later Stage 1 draft: photo posts, formatting preservation, owner scheduling choices, queue/cancel and Russian replies. It reports 171 tests and local workerd 13/13, but real D1 and real Telegram for this version were not checked; not deployed. A migration is required for deployment.
- PR #18 Stage 2 is explicitly not deployed. PR description says later 2.3 was deployed on owner approval; verify exact live commit before relying on it.
- Production baseline historically reported as d259a10; re-check current live deployment before any operational claim.
- Never apply migrations or deploy without explicit approval.

## 8. Audit / release-gate work
- PR #14/#15/#16/#17 represent successive R5 audit/release-gate work; drafts must not be treated as production.
- PR #17 R5.4: D1 reserve hardening, draft only.
- PR #23 FOX WATCHDOG CI/trusted PR gate is a draft; it cannot protect its own initial introduction and still needs owner review and required-check configuration.
- PR #24 FM-AUDIT-EXPORT R1.3.1 strict Ed25519 validation: draft; outstanding out-of-band keyring anchor, key provisioning, constant-time signing concern and independent review.
- PR #25 FM-AUDIT-EXPORT R1.4 rev.4: specification-only draft; not implementation. Baseline promotion unauthorized.
- PR #21/#22 Approval Gateway drafts describe approval recording/identity flows, not a deployed executor. No live endpoint or connected execution path is established by those PR descriptions.
- Do not create owner/recovery keys, promote baselines, change account settings or perform key ceremonies without explicit owner approval.

## 9. Media analytics — historical and conflicting
A 2026-12-26 historical report contains inconsistent view snapshots:
- One report: Wow Signal 1,079 views / 693 engaged / 52.91%; Dyatlov Pass 1,140 / 613 / 57%; Dead Man's Pocket 137 / 66 / 40.45%.
- Another report: Wow Signal 1,198 views; Dyatlov Pass 1,201 views.
- Reported retention drops: Wow Signal −13.8 percentage points at 4.9–7.6s; Dyatlov Pass −20.3 at 4.2–6.6s; Dead Man's Pocket −37.9 at 5.9–8.3s.
Treat these as historical reported values only. Current analytics and full six-Short audit are NOT VERIFIED. Re-query platform analytics before making decisions; do not reconcile by guessing.

## 10. Repository snapshot / known PRs (2026-12-26)
Repository: `Vetal9001/Vetal`, default branch reported as `master`.
Relevant open PRs seen in the connected GitHub search:
- #11 FOX COMPUTE MESH / ROBOCOP — DRAFT.
- #18 NOCT Desk 2.0 Stage 1 — DRAFT.
- #17 R5.4 D1 reserve — DRAFT.
- #25 FM-AUDIT-EXPORT R1.4 rev.4 — DRAFT.
- #24 FM-AUDIT-EXPORT R1.3.1 — DRAFT.
- #23 FOX WATCHDOG baseline CI/trusted gate — DRAFT.
- #22/#21 FOX Approval Gateway — DRAFT.
- #16 R5.3, #15 R5.2, #14 R5.1 — audit chain drafts.
- #13 NOCT Desk v0.2.0 — PR description reports limited live deployment/checks.
- #6 Skills/design/context pack — open, non-draft PR; branch `fox-media/skills-design-context-2026-12-20`. Its files are not on `master` based on direct path checks.
- #10 Blender module packaging — DRAFT; packaging success is not a rendered MP4.
This list is a dated snapshot, not a substitute for re-querying GitHub.

## 11. Current next actions
1. Reconcile this pack with the live default branch and all relevant PR heads.
2. Resolve legacy NOCT conflicts in the design docs without deleting historical rationale.
3. Build a verified evidence ledger for ROBOCOP: CI vs public API vs provider contract vs real GPU execution.
4. Reconcile actual NOCT Desk production commit and migration state.
5. Re-query YouTube/Telegram metrics and preserve timestamped snapshots.
6. Produce a Claude iPhone handoff bundle; installation/import into Claude is an owner-side action unless an authorized connector becomes available.

## 12. Required reporting format
**VERDICT** — concise state.  
**VERIFIED** — exact commit, test run, real account or artifact evidence.  
**NOT VERIFIED / CONFLICT** — claims lacking evidence or inconsistent values.  
**BLOCKERS** — only actual blockers.  
**NEXT ACTION** — one concrete, safe step.

Never say "done" for an operation that was only proposed, documented or tested in a mock environment.
