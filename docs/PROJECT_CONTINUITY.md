# FOX MEDIA — Project Continuity and Decision Log

**Status:** owner-approved operating rule  
**Purpose:** preserve project decisions and implementation state in GitHub so work can resume without reconstructing context from chat history.

## Source of truth

GitHub is the durable source of truth for FOX MEDIA project work. Chat is the working interface; it is not the only record of decisions. Before continuing an existing task, consult the relevant project documents, current branch and open pull requests rather than relying only on conversational recollection.

## What must be recorded

For every material project discussion or decision, update the relevant project documentation in the same working session whenever practical. Record:
- the decision or requirement in clear, reusable language;
- its rationale when that affects future choices;
- constraints, approvals and explicit non-approvals;
- status: proposed, approved, implemented, blocked, superseded or pending owner input;
- affected files, branch, commit or pull request when implementation occurs;
- unresolved questions and the next required input.

This includes character design and behaviour, visual direction, story and editorial rules, production standards, tool and architecture choices, quality gates, publishing permissions, budgets, privacy boundaries and workflow changes.

## What not to store by default

Do not copy entire chat transcripts. Store the durable project knowledge, not conversational filler. Do not place unrelated personal conversation, credentials, access tokens, private account identifiers or sensitive personal information in the repository. Owner-supplied media should not be committed unless the owner explicitly approves that specific upload. Summarize only the project-relevant observations from approved reference media.

## Update workflow

1. Identify the relevant source-of-truth document before making a change.
2. Check the current branch and fetch the latest file version before editing.
3. Add the decision to the most relevant document; avoid creating duplicate competing specifications.
4. Update this log or a focused decision record when the change affects multiple workstreams or future operating rules.
5. Record the resulting commit SHA and PR link/status in the chat response. Never claim a change, test, CI run, merge or publication unless verified.
6. If a conversation produces a material project decision but no repository write is possible, explicitly mark it **not yet recorded in GitHub** and carry it forward as a pending documentation task.
7. At the end of a substantial work session, leave a concise handoff: completed work, exact repository locations, current branch/PR, verification state, open issues and next action.

## Approval and safety boundaries

Documentation of a request is not authorization to execute unrelated actions. Preserve all existing owner-approval gates. In particular, do not merge, deploy, publish, connect accounts, upload private media, spend money, enable paid services or change access permissions without the required explicit approval. The standing project budget remains 0 EUR unless the owner changes it explicitly.

## Continuity rule for assistants and agents

At the start of work, read this document and the relevant design, character, production and decision records. At the end, write back every new durable project decision and implementation result. If context is incomplete, report the gap rather than inventing prior decisions. Keep documents concise, internally consistent and actionable.

## Session checkpoint — 2026-12-20

**Repository:** `Vetal9001/Vetal`  
**Working branch:** `fox-media/skills-design-context-2026-12-20`  
**Active pull request:** [PR #6](https://github.com/Vetal9001/Vetal/pull/6) — remains open and unmerged; documentation work is not approval to merge.

### Current NOCT documentation state
The following source-of-truth documents were re-read on this checkpoint:
- `docs/NOCT_CHARACTER_BIBLE.md` — canonical character and performance grammar, including the open-palm presentation gesture and skilled handling of the personal dexterity object.
- `FOX_MEDIA_DESIGN.md` — production-facing staging, movement, animation quality controls and object-handling direction.
- `docs/NOCT_OWNER_REFERENCE_NOTES.md` — owner-reference observations, interpretation boundaries, approved object details and pending inputs.
- `docs/PROJECT_CONTINUITY.md` — operating policy for durable project records.

### Reference and pending input
- The only owner-supplied personal reference currently authorized for this phase is `IMG_7227.mp4`; use only project-relevant observable performance cues from it.
- No Google Photos or iCloud access, scanning, synchronization or ongoing cloud connection is authorized.
- NOCT's dexterity object is an approved recurring character detail. He is skilled with it, but exact tricks, grip transitions, timing and movement vocabulary remain pending the owner's demonstration video.
- Do not infer further personality or psychological traits from the short clip. Current adopted traits are limited to observable screen-performance mechanics already documented in the character files.

### Operating instruction reaffirmed
The owner has confirmed to proceed with preserving material FOX MEDIA discussions and decisions in GitHub. Continue recording durable project requirements, approvals, constraints, implementation state and next inputs in the relevant source-of-truth documents during each substantial work session. Do not store raw chat transcripts or unrelated personal details. If a material decision cannot be committed, explicitly mark it as not yet recorded in GitHub.

### Next resume action
When the owner supplies the promised demonstration video, review only that supplied file and update the dexterity-object handling specification with observed mechanics. Until then, keep animation brief, controlled and physically plausible; do not invent named tricks.


## Historical decision inventory — 2026-12-20

A cross-reference inventory of durable decisions, project constraints, architecture, roadmap, platform strategy, pilot status, open audit items and current PR states is maintained in [`docs/FOX_MEDIA_DECISION_INVENTORY.md`](./FOX_MEDIA_DECISION_INVENTORY.md). Treat it as a navigation and handoff document; each subsystem's detailed source-of-truth remains in its focused specification. The inventory explicitly distinguishes proposal, implementation, tests, end-to-end verification and owner approval.


## Full baseline audit checkpoint — 2026-12-20 23:40 Europe/Prague

**Audit report:** [FOX MEDIA Baseline Audit](https://github.com/Vetal9001/Vetal/blob/fox-media/consolidated-update-spec-2026-12-20/docs/FOX_MEDIA_BASELINE_AUDIT.md)  
**Audit branch:** fox-media/consolidated-update-spec-2026-12-20  
**Audit report commit:** d8adbe15cbbe3cc0f5ec90c14b78da1e16ba6f01  
**PR:** [#3](https://github.com/Vetal9001/Vetal/pull/3) — open, draft, unmerged.

### Verified conclusions

- All eight PRs remain open and unmerged. master is an incomplete backup pipeline branch, not the current integrated FOX MEDIA system.
- No current MP4 export could be independently verified from the tracked repository. FM-001's registry row references an MP4 absent from the inspected trees; its editorial score is 82, below the 85 threshold. FM-002 is 77 and visuals are pending.
- The two renderers are not equivalent; the active entry point remains ambiguous, and master setup.sh omits PocketSphinx required by the forced-alignment path.
- PR #2 NOCT Desk records 108/108 emulated tests; real D1 and Telegram integration remain unverified. Its PR title says v0.1.4 while branch files say v0.1.5; it targets a non-master branch.
- PR #4 QC unit tests, PR #6 Skills packaging, PR #7 deployer tests, and PR #8 distribution-gate tests passed, but none proves an end-to-end video export or live publication.
- fox-image-mcp is an unassociated branch, not a PR or deployment. Its local 103-test suite uses a fake model. Wrangler KV namespace IDs and approval/privacy controls require fixes before any deployment.
- DT-001 Mary Celeste is a text/shot-list draft with no rendered media. Its source list needs correction for the inaccessible HISTORY.com link and the 4/5 December sea-time date distinction.

### Session boundaries

This was a read-only audit plus documentation commits only. No PR was merged; no deployment, publication, paid resource, credential change, production D1 test, or private-media upload occurred. The audit report records P0/P1 remediation and the 2026-12-21 sprint plan. Treat all unverified production claims as UNKNOWN until the exact artifact and test evidence are available.


### Library asset review addendum

- Targeted Library search did not surface the FM-001 MP4 referenced by registry.csv.
- Candidate NOCT character-sheet and dexterity-object illustrations exist in the Library but are not in GitHub and are not confirmed as canonical. The sheet includes unapproved candidate details (red scarf, ear notch, red vertical pupils, PHANTOM variant); the object illustration does not prove the real fishing-line construction or handling technique.
- Do not use or commit these candidate images as production references until the owner explicitly approves them. Preserve the owner-confirmed character bible and physical reference as the source of truth.
