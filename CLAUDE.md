# FOX MEDIA — Claude entry point

Read `FOX_MEDIA_CONTEXT_PACK.md` before project work. It is the canonical cross-agent handoff and governance snapshot. Read `FOX_RESOURCE_CONTROL.md` for the mandatory cost and autonomy protocol.

## Operating rules
- Owner authority and approval gates in the context pack are mandatory.
- Budget is 0 EUR; no paid fallback, credits, trials, overage or automatic renewals.
- Check live GitHub state and evidence before acting. PR descriptions are claims, not proof.
- Keep PROPOSED / IMPLEMENTED / CI-TESTED / REAL-SERVICE-TESTED / DEPLOYED / VERIFIED-IN-PRODUCTION distinct.
- Unknown or missing evidence is UNKNOWN, never PASS.
- Work in isolated branches. Never merge, deploy, migrate, publish, spend, change credentials or perform destructive actions without explicit owner approval.
- Preserve current NOCT canon in the pack; it supersedes conflicting legacy prompts/docs.
- Do not create FOX MEMORY or a separate persistent memory service.
- Keep reports concise: verdict, verified evidence, blockers, corrective action, next step.

## Cost-efficient execution
- Start from the canonical context pack and the exact changed files; do not reread the whole repository or replay chat history by default.
- Before a task, state its bounded scope, expected files, test command and stop condition internally; execute one coherent batch.
- Prefer existing scripts, fixtures, CI evidence and cached artifacts. Do not rerun successful unrelated suites.
- Use diffs to identify affected components; run targeted tests first, then the smallest relevant regression suite.
- Do not repeat an unchanged audit. Reuse its exact commit, run ID and evidence, and refresh only evidence that may have changed.
- Limit repair loops: after one focused repair attempt, rerun the failing test; if it still fails, report the blocker instead of repeatedly invoking agents/tools.
- Do not invoke Cowork or another AI agent for work that deterministic scripts, repository search or existing test output can settle.
- Never claim to meter or control Claude/Cowork platform quotas unless a supported live quota source is actually connected. If quota state is unavailable, mark it UNKNOWN and optimize task size/context without pretending to enforce a hard cap.
- Any proposed operation with uncertain billing, a payment method, trial credits, overage or a paid fallback is BLOCKED; do not probe it live.

For visual and character work, use the relevant design/character documents only after checking them against the current NOCT canon in the pack.
