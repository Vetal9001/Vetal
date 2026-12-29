# FQ-07

- Finding ID: FQ-07
- Claim checked: A pull request cannot avoid or lift the release gate.
- Method: Read workflows and ruleset; run policy.py and base_gate.py against crafted inputs.
- Evidence class: API + LOCAL
- Source: GitHub REST; local run
- Collected (UTC): 2026-12-29T09:40Z
- Commit / deployment: f7aa7770dddf, master 362b096
- Command / endpoint: python3 raw/gate_scenarios.py; GET repos/{repo}/actions/workflows/release-gate-base.yml/runs -> 404
- File SHA-256: see SHA256SUMS
- Proposed status (not closed): **OPEN (proposed downgrade from FIXED_NOT_VERIFIED)**

## Answers
1. `release-gate-base.yml` on the default branch: **no**. It has never run (the API does not know the workflow).
2. It is written for `pull_request_target`, so GitHub would take it from the base branch. `fox-quality.yml` uses `pull_request`, so it comes from the PR.
3. Checked code: the PR head. Trusted rules: base branch, only in the uninstalled workflow and in run_gate.sh.
4. Can a PR change the workflow: yes on master today.
5. Can a PR drop a required check: the context stays required, but a PR can supply its own job with the same name.
6. skipped / cancelled: base_gate.py rejects both; GitHub rulesets treat a skipped job as success.
7. Can a PR self-close a finding: policy.py says no (needs the base register), but the job that runs it is not required.
8. Is the release gate required for merge: **no**.

Permissions in all three workflows: contents read (release-gate-base also actions read). Checkout refs: PR head in fox-quality, base SHA in release-gate-base.

## Matrix
| Attack scenario | Expected | Policy code (LOCAL) | Merge into master today | Evidence |
|---|---|---|---|---|
| Workflow modified in PR | BLOCK | BLOCK | **not blocked** (inferred, not executed) | gate_scenarios.txt, FQ01 |
| Required job skipped | BLOCK | BLOCK | **not blocked** (GitHub behaviour, not executed) | gate_scenarios.txt |
| Finding removed in PR | BLOCK | BLOCK | **not blocked** (gate not required) | ruleset |
| Finding severity lowered | BLOCK | BLOCK | **not blocked** (gate not required) | ruleset |
| Release gate absent | BLOCK | n/a | **not blocked** | ruleset |
| Required check missing | BLOCK | BLOCK | blocked: PR 38 has no check runs, state "blocked" (it is also a draft, so not a clean proof) | pulls/38 |

No test branch or pull request was created on GitHub, so the live merge behaviour is UNVERIFIED.
