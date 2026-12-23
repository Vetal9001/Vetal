# TEST_MATRIX R5.1

Run local, commit a2cc959916f66e9fddaeab9d38e4870211833cd7, 2026-12-23T00:24:54Z (node v22.23.5, python 3.13.18)

PASS 17 / FAIL 0 / EXPECTED_DEFECT 1 / NOT_RUN 6

| Component | Check | Status | Tests | Version | Note |
|---|---|---|---|---|---|
| noct-desk | unit+regression(emulated) | PASS | 143 | a2cc959 |  |
| noct-desk | quality-policy | PASS | 27 | a2cc959 |  |
| noct-desk | gate-mutations | PASS | 19 | a2cc959 |  |
| noct-desk | budget-monitor | PASS | 4 | a2cc959 |  |
| noct-desk-deployed | own-tests(emulated) | PASS | 38 | d259a10 |  |
| audit-export | tests | PASS | 13 | 88accf0 |  |
| compute-mesh | tests | PASS | 31 | 9cc4e92 |  |
| blender-module | tests | PASS | 7 | f3c7604 |  |
| distribution-gate | tests | PASS | 12 | d80dcac |  |
| qc-hardening | tests | PASS | 16 | 8fa2213 |  |
| distribution-gate-fix | tests | PASS | 31 | 856832c |  |
| skill-deployer | tests | PASS | 8 | d4a648f |  |
| noct-desk | workerd+localD1 e2e+540 | PASS | 14 | a2cc959 |  |
| noct-desk | baseline comparison b6a0cca | PASS |  | a2cc959 | pure 90/4 ; overlay 93/11 ; candidate 104/0 |
| image-studio | local integration | PASS |  | 1e3b9fe | 100/100 passed |
| distribution-gate | missing file refused (PR #8 as is) | EXPECTED_DEFECT |  | d80dcac | approves a release whose file does not exist |
| distribution-gate-fix | missing file refused (R5.1 QB-03 branch) | PASS |  | 856832c |  |
| repository | secret pattern scan | PASS |  | a2cc959 | 0 hits |
| qc-hardening | real video file | NOT_RUN |  |  | no --video |
| project-files components | all | NOT_RUN |  |  | no --project-files |
| production-line | render integration | NOT_RUN |  |  | needs pycairo/Kokoro models and a long render |
| performance-lab | any | NOT_RUN |  |  | component does not exist |
| noct-desk | real Cloudflare D1 | NOT_RUN |  |  | OWNER APPROVAL REQUIRED: separate test database |
| noct-desk | real Telegram (this version) | NOT_RUN |  |  | OWNER APPROVAL REQUIRED: not deployed |

## Release gate

BLOCKED

- open finding FQ-01 (P1, FIXED_NOT_VERIFIED)
- open finding FQ-07 (P1, FIXED_NOT_VERIFIED)
- open finding QB-01 (P1, BLOCKED_OWNER_APPROVAL)
- open finding QB-02 (P1, OPEN)
- open finding QB-03 (P1, OPEN)
- open finding QB-04 (P1, BLOCKED_OWNER_APPROVAL)
- open finding QB-05 (P1, BLOCKED_OWNER_APPROVAL)
- EXPECTED_DEFECT distribution-gate/probe (QB-03, P1)

## Findings

| ID | Severity | State | Tests |
|---|---|---|---|
| FQ-01 | P1 | FIXED_NOT_VERIFIED | quality/test_policy.py; quality/test_workflows.py |
| FQ-02 | P2 | FIXED_NOT_VERIFIED | R5-12 (5 tests, noct-desk/test/r5b.test.js) |
| FQ-03 | P2 | FIXED_NOT_VERIFIED | quality/compare_baseline.py |
| FQ-04 | P2 | FIXED_NOT_VERIFIED | read-only collection, no unit test |
| FQ-05 | P2 | BLOCKED_OWNER_APPROVAL | none |
| FQ-06 | P2 | FIXED_NOT_VERIFIED | quality/make_report.py |
| QB-01 | P1 | BLOCKED_OWNER_APPROVAL | R5-01..R5-12 |
| QB-02 | P1 | OPEN | none |
| QB-03 | P1 | OPEN | tests/test_distribution_gate.py (31, branch claude/r5.1-qb03-approval); distribution-gate-fix/probe |
| QB-04 | P1 | BLOCKED_OWNER_APPROVAL | none |
| QB-05 | P1 | BLOCKED_OWNER_APPROVAL | none |
| NF-01 | P2 | OPEN | noct-desk/test-d1/counter.test.js (12 tests) |
| FQ-07 | P1 | FIXED_NOT_VERIFIED | quality/test_policy.py; quality/test_workflows.py; quality/mutation_gate.py |
