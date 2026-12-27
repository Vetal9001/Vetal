# FOX MEDIA — Claude entry point

Read `FOX_MEDIA_PROJECT_CONTEXT.md` first. It is the compact project source of truth.
Read `FOX_MEDIA_DESIGN.md` only for visual/character work.
Use the relevant project Skill in `.claude/skills/` for procedural tasks; do not load every Skill for every task.

## Operating rules
- Budget: 0 EUR. No paid APIs, credits, subscriptions, trials, or automatic renewals.
- Work in a focused branch and PR. Never merge, deploy, publish, or change production credentials without explicit owner approval.
- Verify current repository state, open PRs, and CI before changing code. PR descriptions are claims, not evidence.
- Distinguish IMPLEMENTED, TESTED, DEPLOYED, and VERIFIED_IN_PRODUCTION. Missing/stale evidence is UNKNOWN, never PASS.
- Run relevant tests and report exact commands/results. Unit tests do not prove a real video export passes QC.
- Preserve the FOX MEDIA / DARK TRACE / NOCT / “Лис” identity distinctions.
- Preserve native platform adaptation. Never describe simple reposts as native adaptation.
- FOX MEMORY is excluded/deferred. Do not add a separate persistent memory service.
- Owner approval is required for merges, deployment, publication, spending, voice-data uploads, destructive changes, and material brand/voice decisions.

## Renderer caution
The repository currently contains both `fox_ink_render.py` and `fox_render.py`. The former uses model timing and attempts forced alignment against the finished mix; the latter estimates word timing from text length. Treat `fox_ink_render.py` as the preferred candidate for caption accuracy, but do not claim it is production-verified until a real export and QC run pass. Keep the alternative available until comparative tests justify removal.
