# FOX MEDIA — Canonical Context Pack
**Snapshot:** 2026-12-27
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

## 6A. Procedural / media rendering
- The current FM-001 and FM-003 candidates are rendered by `fox_ink_render.py`, Python/Pillow procedural frame generation and FFmpeg/H.264 encoding. Blender is not used by this candidate workflow.
- Standalone PR #10, `FOX BLENDER MODULE — zero-cost scene rendering bootstrap`, remains an open DRAFT and is not evidence for the current FM-001/FM-003 MP4 exports.
- Canonical launch PR #32 is the current source for FM-001 v4 and FM-003 D.B. Cooper.
- Setup installs dependencies in a free Ubuntu/GitHub Actions environment and uses bundled/pinned fonts, Pillow-generated scenes, Kokoro voice assets and FFmpeg.
- Procedural render run `52139482786` succeeded and uploaded two candidate MP4s plus review files:
  - FM-001: 74.76 s, 4485 frames.
  - FM-003: 71.49 s, 4289 frames.
- A successful workflow and local/CI QC do not prove Blender usage, final owner-acceptable visual quality, exact audio/caption correctness or publication readiness.
- Final gate: phone review with sound, exact-file approval, independent visual/pacing audit, technical QC PASS and editorial score >=85/100.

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

## 10A. Verified repository update (2026-12-27)
- Default branch: `master`.
- PR #30 was merged as commit `362b096` (`ci(robocop): add manual Cloudflare billing preflight to master (#30)`).
- The workflow `FOX ROBOCOP — Cloudflare read-only billing preflight` is registered as active on `master`.
- Dispatch run `51948665948` passed 6 unit tests, then failed in credential validation.
- The failure happened before any Cloudflare GET or inference request: `CLOUDFLARE_ACCOUNT_ID` was absent or invalid.
- Repository secret names still required for real-service execution:
  - `CLOUDFLARE_ACCOUNT_ID`
  - `CLOUDFLARE_BILLING_READ_TOKEN`
- No secret value was or will be stored in the repository or chat.
- PR #32 is the canonical launch-readiness proposal for two DARK TRACE candidates.
- Launch-preflight contract run `52139097149` and registry-alignment run `52139620460` (8/8 tests) are CI evidence only.
- PR #32 reports FM-001 v4 at 85/100 and FM-003 v1 at 86/100 as provisional script-only scores; neither is publication-ready.
- Successful procedural render run `52139482786` produced both candidate MP4 files and uploaded review artifact `17989134424` (`dark-trace-launch-candidates-15`, 289657846 bytes). This run did not use Blender.
- Verified render outputs: `FM-001.mp4`, 74.76 seconds / 4485 frames; `FM-003.mp4`, 71.49 seconds / 4289 frames.
- Both files passed the pipeline technical QC: 1080x1920, 60 fps, H264, 12-20 Mbps, AAC 48 kHz, no freezes and A/V sync within the gate.
- FM-001 review uses the Dyatlov Pass / tent scene and an illustrated INK NOIR night-mountain visual language.
- FM-003 review uses evidence-document, flight ticket and parachute/ransom graphic sequences, without inventing an identity or ending.
- The downloaded package includes MP4, QC JSON, contact sheet, SRT, voice-only WAV and SHA256 for each candidate.
- These are render/post-production candidates, not yet a final published master. The next media test must include phone playback with sound, exact subtitle/audio review and post-processing decisions.
- The workflow also generated QC JSON and contact sheets, but owner phone review with sound, exact caption/audio verification and independent technical/editorial release review are still required.
- No real publication or scheduling is verified.
- PR #33 is superseded and must not be merged or used as the canonical preflight implementation.
- PR #26 is the context-pack proposal; this snapshot is an update for the current evidence window, not proof that the context-pack PR is merged.
- Open PR #21 has merge conflicts and is not a release candidate.

## 11. Current next actions
1. Merge or update PR #26 so this context snapshot is present on the default branch.
2. Add the two required Cloudflare repository secrets through GitHub Settings; never send secret values in chat or commits.
3. Rerun the Cloudflare billing preflight only after credential validation passes.
4. Use PR #32 as the canonical DARK TRACE launch candidate; keep FM-002 development-only.
5. Reconcile the next render result against exact files, real MP4 inspection and independent technical/editorial review.
6. Reconcile actual NOCT Desk production commit and migration state.
7. Re-query YouTube/Telegram metrics and preserve timestamped snapshots.

## 12. Required reporting format
**VERDICT** — concise state.
**VERIFIED** — exact commit, test run, real account or artifact evidence.
**NOT VERIFIED / CONFLICT** — claims lacking evidence or inconsistent values.
**BLOCKERS** — only actual blockers.
**NEXT ACTION** — one concrete, safe step.

Never say "done" for an operation that was only proposed, documented or tested in a mock environment.
