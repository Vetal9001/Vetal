# FOX MEDIA — Resource and autonomy control

**Policy version:** 1.0  
**Owner budget:** 0 EUR  
**Scope:** routine work across FOX MEDIA repository, AI-assisted planning and the media pipeline.

## 1. Objective

Run routine production and maintenance autonomously within the owner's explicit permissions. Preserve DARK TRACE / NOCT quality. Reduce waste in orchestration, context loading, repeated audits and retries before considering any change to the production toolchain.

## 2. Permission boundary

### Autonomous, while free and reversible
- Read repository files and current PR/CI evidence.
- Diagnose issues and make focused changes on isolated branches.
- Run deterministic local tests and existing lightweight free CI checks.
- Reuse verified artifacts and evidence when their commit and inputs are unchanged.
- Prepare recommendations, reports and draft PRs.

### Owner approval required
- Any payment, credit purchase, paid API, trial, subscription, overage or paid fallback.
- Creating accounts/services, connecting new providers, changing billing or access settings, or handling credentials.
- Uploading private or owner-provided assets to third parties.
- Publishing, scheduling, or sending public content.
- Merge, deployment, migration, production mutation, destructive deletion or strategy/brand changes.

Approval is action-specific. A yes to one operation does not authorize adjacent operations.

## 3. Zero-cost fail-closed rule

Treat unknown billing as blocked. A resource is not "free" merely because it advertises a free tier or has promotional credits. Reject it if any of the following is unknown or unsafe: payment-method requirement, overage behavior, trial-credit dependence, automation permission, commercial-use rights, data handling, or owner authorization.

Never automatically fall back to a paid provider. If no verified zero-cost resource is eligible, stop the job and report the blocker.

## 4. AI and context consumption protocol

- Read this policy and the canonical context pack once per work session; then retrieve only files required for the current task.
- Use the exact changed-file list and diff before opening unrelated project areas.
- Batch related work into one bounded task with a clear expected result and stop condition.
- Reuse prior test results only when the tested commit, configuration and inputs are unchanged.
- Run the smallest relevant test set first. Run the broader regression suite only when the changed surface or targeted result warrants it.
- Do not repeat an audit whose inputs have not changed. Record the source commit, CI run ID and date so later work can reuse the evidence.
- Do not start multiple agents for work that repository search, deterministic scripts or existing CI can answer.
- Allow one focused repair attempt, then rerun the failing test. If it remains failing, stop and report rather than entering an open-ended retry loop.
- Prefer deterministic/local processing and already-authorized free infrastructure. Do not lower render resolution, frame rate, bitrate, audio quality, character fidelity or QC thresholds to save credits.

## 5. Platform quota observability

The repository does not currently establish a live integration that reads or controls Claude/Cowork platform quotas. Therefore:
- Never claim to meter, cap, reserve or automatically stop Claude/Cowork usage unless a supported live quota source and enforcement mechanism are connected and tested.
- Treat a screenshot or user-provided usage page as a point-in-time observation, not a live API.
- If the current platform quota is unavailable, mark it **UNKNOWN**. Reduce context and task duplication, but do not describe that as a hard quota guarantee.
- Project-level provider quota forecasts are only as reliable as the timestamped snapshots supplied to them. They are forecasts, not live polling.

## 6. Production and quality gates

- Keep the approved roadmap: WATCHDOG → TREND RADAR → PRODUCTION LINE → PERFORMANCE LAB after real publications and usable analytics.
- Do not add a new subsystem unless it removes a verified bottleneck or unlocks a required production capability.
- No script, storyboard, code test or render command is a substitute for inspecting the actual exported MP4.
- Keep existing standards: vertical 9:16, at least 1080×1920, H.264, 12–20 Mbps, AAC 48 kHz, target 60 FPS; 30 FPS only with explicit owner approval.
- Publication remains owner-approved.

## 7. Required task record

For each material task, record:
- Scope and files changed.
- Baseline commit and baseline evidence.
- Targeted test command and result.
- Post-change commit and post-change evidence.
- Any unknowns, owner gates and possible external cost.
- Whether quality behavior changed (expected answer: no, unless explicitly approved).

## 8. Stop conditions

Stop immediately if:
- A task requires money, credits, unverified billing or an unapproved provider.
- A step would cross an owner-only permission boundary.
- A repeated failure remains after one focused repair attempt.
- The evidence is insufficient to claim PASS.
- Cost reduction would require lowering approved media quality.

**Default action on uncertainty: stop, preserve state, report the exact blocker.**
