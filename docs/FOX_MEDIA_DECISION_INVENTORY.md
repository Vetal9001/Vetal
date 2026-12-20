# FOX MEDIA — Historical Project Decision Inventory

**Audit date:** 2026-12-20  
**Repository:** `Vetal9001/Vetal`  
**Working branch:** `fox-media/skills-design-context-2026-12-20`  
**Purpose:** consolidate durable decisions recovered from prior FOX MEDIA discussions and cross-check them against the current GitHub proposals. This is an inventory and handoff, not proof that every subsystem is implemented or production-ready.

## 1. Owner-approved operating constraints

- **Budget:** 0 EUR. No paid APIs, subscriptions, credits, trials, auto-renewals, paid compute or infrastructure unless the owner explicitly changes the budget.
- **Authority:** routine, reversible, low-risk work and tests may proceed in isolated branches. Merge, deploy, publish, release, spending, credential/access changes, destructive actions, private-media uploads, and material brand/voice decisions remain owner-gated.
- **Publishing:** no publication without explicit owner approval. A release manifest approval is bound to the exact content digest and exact target platforms; it is not permission to upload automatically.
- **Truthfulness:** distinguish IMPLEMENTED, TESTED_IN_EMULATION, TESTED_IN_ISOLATED_LIVE_ENVIRONMENT, DEPLOYED and VERIFIED_IN_PRODUCTION. Missing evidence is UNKNOWN, never PASS.
- **Quality:** editorial target >=85/100, plus factual/legal/rights/privacy clearance and actual exported-media technical QC PASS. Score cannot override a failed gate.
- **No virality guarantees.** Evaluate potential, not guaranteed recommendation reach.
- **Identity separation:** FOX MEDIA (parent), DARK TRACE (channel), NOCT (fictional character), and owner stage identity “Лис” are distinct.
- **Project record:** GitHub is durable source of truth for material project decisions. Do not copy raw chat transcripts or unrelated personal/private data.

## 2. Brand, channel and content strategy

- First channel: **DARK TRACE**, English-first, faceless documentary/mystery content: mysteries, documented real events, unusual facts and human psychology.
- Accept rough creative seeds in Russian; the owner should not need to prepare polished briefs. Research and a canonical claim ledger must precede factual scripting.
- English is the default master version. Produce Russian, Czech or other languages when requested. Localize idiom, hook, rhythm, CTA, captions, titles and metadata; do not literally translate. All language versions share one verified fact base.
- YouTube is the primary monetization home. TikTok and Instagram Reels are native discovery channels; do not assume platform payouts before in-account eligibility checks. Other platforms are deferred pending analytics.
- Platform outputs must be natively adapted, not identical reposts with only captions/crops changed.
- Telegram is a persistent community layer: public channel plus linked discussion group. Use viewer questions as research candidates, not facts. Moderation capacity must exist; reduce cadence rather than leave an unmanaged group open to spam.
- Telegram monetization is staged: first audience/trust, then native rewards only after eligibility is verified in the actual account, then optional paid tier/sponsors only after real demand. No revenue assumptions before measured reach/conversion and withdrawal/tax eligibility checks.

## 3. NOCT and creative direction

- NOCT is the recurring original upright anthropomorphic fox investigator, tall/lean, composed, intelligent and mysterious.
- Visual identity: **INK NOIR — RED ACCENT**, premium illustrated Dark Graphic Novel. T1 VELVET base; T2 PLUSH for close-up surface detail only. No toy-like/plush overall look, photorealistic 3D or childish cartoon styling.
- NOCT participates in scenes, inspects evidence and interacts with the environment; he is not a static portrait overlay.
- Character premise/backstory, motive, flaw, fear, moral code, voice direction and CASE ZERO are documented in `FOX_MEDIA_DESIGN.md` and `docs/NOCT_CHARACTER_BIBLE.md`.
- One owner-supplied clip, `IMG_7227.mp4`, is the only approved personal reference for this stage. Use observable physical presentation cues only; do not infer stable personality, values, humour, social habits or vocal traits. No Google Photos/iCloud scanning, sync or ongoing cloud access.
- NOCT's recurring dexterity object is documented in the character files: approx. 17 cm, two sides connected by fishing line, rounded ebonite plates/links, elongated weighted ends, carved “L” on the lower part of one weight. NOCT is skilled with it; detailed tricks, grip transitions and rhythm remain pending the owner's demonstration video. Do not invent a trick repertoire.
- The relaxed open-palm presentation gesture is a provisional adopted acting cue, not a psychological diagnosis or permanent pose.

## 4. Production and technical acceptance

- Target format: vertical 9:16, at least 1080x1920, H.264, 12–20 Mbps, AAC 48 kHz, target 60 FPS. 30 FPS only with explicit owner approval.
- Avoid stutter; inspect the actual rendered export. Scripts, storyboards, source code and unit tests do not establish end-to-end video QC.
- Production chain: research/claim ledger -> script/localization -> narration -> illustrated scene plan/assets -> edit/render -> actual-export QC -> platform-specific release package -> owner approval -> manual/authorized release.
- Asset provenance and commercial-use rights must be tracked. No unlicensed archival image reuse or unreviewed provider uploads.
- Voice baseline previously selected: Kokoro-82M `am_fenrir` pending verification in the actual target workflow. Voice-cloning research may be conducted, but owner voice recordings must not be uploaded to a provider without explicit approval of that provider and its data handling.
- Both `fox_ink_render.py` and `fox_render.py` exist and are not interchangeable: the former attempts forced alignment against final audio; the latter estimates word timing. Do not delete either without comparative export evidence. PocketSphinx dependency was identified as missing from baseline setup and addressed in the Skills proposal; verify current branch and CI before claiming the full runtime works.

## 5. Architecture and agent roadmap

Owner-selected rollout order:
1. **FOX WATCHDOG** — evidence-based health/task monitoring and failure detection.
2. **FOX TREND RADAR** — topic discovery and validation.
3. **FOX PRODUCTION LINE** — repeatable research-to-export production.
4. **FOX PERFORMANCE LAB** — only after real publications and usable channel analytics exist.

**FOX MEMORY** is explicitly excluded/deferred because a centralized memory system is not convenient for the owner. Do not reintroduce it by default.

**FOX TECHNICAL MANAGER (FOX TM)** is the supervisory/control layer described in `docs/FOX_TECHNICAL_MANAGER_SPEC.md`: it verifies agent outputs independently, may perform safe reversible Class A fixes, prepares bounded Class B patches without merging/deploying, and escalates Class C decisions. It must not claim continuous polling unless a real scheduler/trigger exists and is tested.

## 6. Progress visibility and efficiency

- Owner requested an iPhone-friendly visual weekly “before / after” progress report, with evidence of changes, system statuses, tests, failures and unfinished work. A task/code presence is not proof of implementation.
- A LIMIT SAVER approach was discussed: conserve repeated Claude operations and context, not quality controls for NOCT, video QC, factual/legal checks, security, publication controls or budget. This is a proposed operating practice; verify whether its implementation exists before treating it as active automation.
- Context-efficiency: inspect project state once, avoid duplicate docs/agents/tests, batch coherent changes, and leave an exact branch/commit/test/blocker handoff when context is low.

## 7. Repository proposal inventory — verified GitHub state at audit time

All PRs below were checked through GitHub. They are **open and unmerged**; PR descriptions are not proof of production readiness.

| PR | Scope | State at audit |
|---|---|---|
| #3 | Consolidated update queue; FOX TECHNICAL MANAGER specification; read-only baseline audit, NOCT Desk isolated verification, character/voice/renderer work, roadmap and progress reporting | Open, draft, unmerged |
| #4 | Export QC hardening; explicit UNKNOWN handling; ffprobe/ffmpeg and measurement validation; standard-library tests; Actions workflow | Open, unmerged. PR description reports 16/16 unit tests and Actions PASS, but no actual rendered MP4 was available; end-to-end media QC remains unverified |
| #5 | One-day execution sprint for 2026-12-21 from 11:00 Europe/Prague | Open, draft, unmerged; planning document only |
| #6 | Four Claude Skills, compact project context, design system, root CLAUDE.md, validator/ZIP packager, tests and workflow | Open, unmerged. Initial 5/5 test result predates later artifact-workflow edit; latest artifact workflow run and real Claude iPhone import/trigger remain to be verified |
| #8 | Minimal monetization/distribution architecture, fail-closed release manifest gate, Telegram operating plan, Mary Celeste pilot package | Open, draft, unmerged. PR description says CI expected; do not claim tests pass until latest run is inspected. No publishing integration or credentials are present |

Related files confirmed in these PRs:
- PR #3: `docs/FOX_MEDIA_CONSOLIDATED_UPDATE_QUEUE.md`, `docs/FOX_TECHNICAL_MANAGER_SPEC.md`.
- PR #4: `.github/workflows/fox-media-qc-tests.yml`, `fox-media-pipeline/pipeline/fox_qc.py`, `fox-media-pipeline/pipeline/tests/test_fox_qc.py`.
- PR #5: `docs/FOX_MEDIA_ONE_DAY_EXECUTION_SPRINT_2026-12-21.md`.
- PR #6: orchestration, research, story-production and QC Skills; `FOX_MEDIA_PROJECT_CONTEXT.md`; `FOX_MEDIA_DESIGN.md`; `CLAUDE.md`; tooling audit; Skill packaging/tests.
- PR #8: `docs/FOX_MEDIA_MINIMAL_DISTRIBUTION_ARCHITECTURE.md`, `docs/FOX_MEDIA_TELEGRAM_OPERATING_PLAN.md`, `tools/distribution_gate.py`, tests/workflow, and `content/dark-trace/DT-001-mary-celeste/`.

## 8. Pilot content status

**DT-001 — Mary Celeste** is the first pilot story package in PR #8:
- Research dossier and claim ledger exist; core editorial distinction is that the vessel was found adrift, while the fate of the ten people remains unknown.
- The dossier is marked research draft / fact-check complete against listed sources, but still requires final editorial review.
- Platform package and shot list/assets are present as draft production materials.
- No rendered media, actual-export QC PASS, owner release approval, or publication is established by these files. Treat the pilot as DRAFT until those gates are evidenced.

## 9. Open audit items — not yet reconciled

The following work is known from the consolidated update queue or prior project context, but this inventory does not mark it complete:
1. Read-only baseline audit across `master`, named historical branches, all relevant commits/workflows and open PRs; create `docs/FOX_MEDIA_BASELINE_AUDIT.md`. This remains a distinct task from this decision inventory.
2. Audit PR #1 (FM-AUDIT-EXPORT) for implementation, secret/privacy exposure, synthetic test evidence and independent-audit requirement.
3. Reconcile PR #2 NOCT Desk version metadata (reported v0.1.4 vs branch files indicating v0.1.5) and R1–R4 findings; do not merge.
4. Verify NOCT Desk Cloudflare Worker + D1 in an isolated environment, including concurrency, duplicate-send prevention, stale outbox, UNKNOWN delivery recovery, retries, interruption and audit transaction failures. No production credentials or sends.
5. Verify the current renderer entry point, dependencies, repeatable real export and actual-media QC.
6. Verify current CI for PR #4, #6 and #8 at their latest heads; distinguish unit tests from integration and end-to-end evidence.
7. Verify Skill ZIP artifact creation and perform manual Claude iPhone import/trigger check; GitHub cannot silently install Skills into Claude mobile.
8. Verify free-tier tool availability and provider terms at execution time; do not consume credits or enable paid trials.
9. Complete the first DARK TRACE batch, including English master and only requested localizations, while keeping all outputs DRAFT until owner approval.
10. Prepare the owner-requested visual weekly progress report with evidence, not simulated metrics.
11. Verify whether the LIMIT SAVER practice has been implemented beyond its planning issue/specification.
12. For the NOCT dexterity object, wait for the owner's demonstration video before defining specific techniques.

## 10. Next execution order

1. Re-read this inventory and `docs/PROJECT_CONTINUITY.md`.
2. Perform the missing read-only baseline audit and inspect PR #1/#2 and historical branches.
3. Inspect current CI/test evidence at exact current PR heads.
4. Prioritize actual pipeline/export/QC verification and isolated NOCT Desk safety tests.
5. Prepare and review the first DARK TRACE content batch; do not publish.
6. Produce an iPhone-friendly evidence-based progress report.
7. Update this inventory as each item changes state, with exact commit/PR/workflow references.

**Important:** this file is a consolidated map of decisions and known work. It does not merge PRs, deploy services, connect accounts, grant publishing permission, upload owner media, or authorize spending.
