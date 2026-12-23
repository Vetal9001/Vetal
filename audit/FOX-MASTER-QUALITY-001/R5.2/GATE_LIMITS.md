# GATE_LIMITS — R5.2

## Trusted inputs

The proposed `release-gate-base.yml` is intended to run from the default branch under `pull_request_target`.

It:
- checks out only the base SHA;
- fetches the PR commit as Git data;
- does not check out or execute PR code;
- rejects changes to `.github/`, `quality/`, NOCT Desk test harnesses, package manifests, and Wrangler test configuration;
- reads the PR findings register as JSON data;
- uses the default-branch `quality/policy.py`;
- verifies the exact PR head SHA has a successful trusted tests job through the GitHub Actions API;
- uses read-only `contents` and `actions` permissions.

## Trust boundaries

- The PR test workflow is trusted only because its workflow and test harness paths are protected by the base gate.
- The base gate itself is trusted only after it exists on the default branch.
- A successful test job does not mean release policy passed. Open P0/P1 findings still block release.
- The workflow cannot enforce GitHub branch protection by itself.
- The workflow cannot prove the identity of a human approver for QB-03.
- The workflow does not validate production D1, real Telegram, or deployed Worker behavior.

## Current integration chain

The current draft PR chain is:
- PR #2: `claude/project-thread-ttifrv` ← `claude/project-thread-lom67q`
- PR #14: `claude/project-thread-lom67q` ← `claude/r5.1-gate-hardening`
- PR #15: `claude/r5.1-gate-hardening` ← `fox-media/r5.2-independent-release-gate`

None of these PRs targets `master`. The new trusted workflow therefore cannot become active on the default branch through the current chain without an owner-approved integration/bootstrap decision.

## Owner actions still required

1. Install the trusted workflow on the default branch.
2. Enable master branch protection / ruleset.
3. Require the exact trusted gate status check and required tests.
4. Disable administrator bypass.
5. Approve isolated real-D1 validation separately.
6. Approve any merge/deploy separately.

Until those actions are completed, the release gate remains BLOCKED.
