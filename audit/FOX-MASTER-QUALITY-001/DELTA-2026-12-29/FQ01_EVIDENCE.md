# FQ-01

- Finding ID: FQ-01
- Claim checked: CI does not report green when tests fail.
- Method: Run the whole suite on the PR 16 head twice: unchanged, and with one injected failing test; read GitHub job history.
- Evidence class: LOCAL + CI
- Source: temporary worktrees; GitHub Actions
- Collected (UTC): 2026-12-29T09:40Z
- Commit / deployment: f7aa7770dddf
- Command / endpoint: python3 quality/run_quality.py --out DIR --wrangler wrangler@4.176.0
- File SHA-256: see SHA256SUMS
- Proposed status (not closed): **FIXED_NOT_VERIFIED, with gaps**

## Result
- Unchanged: 17 PASS, 0 FAIL, 1 expected defect, 6 not run, exit 0 (raw/suite_normal.log).
- One injected failing test: `noct-desk/unit+regression(emulated)` = FAIL, exit 1 (raw/suite_injected_failure.log). The workerd check also failed there with "connection refused"; both suites ran in parallel, so a port clash is likely but not proven. It is not counted as detection.
- Real history (raw/quality_jobs.tsv): the tests job failed 13 times and passed 34 times. Red examples: https://github.com/Vetal9001/Vetal/actions/runs/51280745845 (feb6a15), https://github.com/Vetal9001/Vetal/actions/runs/51213361350 (83649e5). Green: https://github.com/Vetal9001/Vetal/actions/runs/52280381693 (f7aa777, tests success, release gate failure).
- Missing, broken or empty register blocks the gate (raw/gate_scenarios.txt).

## Workflow files at f7aa777 and on master
- `fox-quality.yml`, `release-gate-base.yml`, `noct-desk-tests.yml` and `quality/` are **absent from master** (362b096). master has only the robocop preflight workflow.
- NOCT Desk tests run: https://github.com/Vetal9001/Vetal/actions/runs/52280381641.

## Gaps
- The suite's `noct-desk-deployed` component tests branch claude/project-thread-ttifrv, not the production commit 2586918. A green run says nothing about production.
- A workflow edited inside a PR is what GitHub runs for `pull_request`; the trusted re-check that would catch it is not installed.
- Real D1 and real Telegram are NOT_RUN.
