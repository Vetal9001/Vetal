# SCORECARD_RECALCULATED — R5.2

## Release readiness

**34/100 — unchanged from R5.1.**

The R5.2 changes are unmerged and not deployed. The R5.1 scoring rule awards no production-readiness credit for unmerged code. The local test results do not prove production operation or owner-controlled security settings.

## R5.2 engineering verification

Executed local checks:
- FOX quality component checks: 17 PASS, 0 FAIL.
- Quality policy/workflow tests: 42/42.
- Mutation tests: 25/25 caught.
- NOCT Desk unit/regression: 145/145.
- Workerd + local D1 E2E: 13/13.
- Local concurrency harness: 540/540.

This is a test-pass summary, not a substitute release-readiness score.

## Why the score is not 90

- FQ-07 trusted base workflow is not installed on the default branch.
- master branch protection is disabled.
- QB-03 human approver identity is not cryptographically proven.
- QB-02 real publication registry is empty/unverified.
- QB-01 production fix is not deployed.
- QB-05 production source inventory is incomplete in Git.
- Real D1, Telegram, production Worker and render checks are NOT_RUN.
- One EXPECTED_DEFECT and six NOT_RUN checks remain.

No category is raised on the basis of an unmerged change alone.
