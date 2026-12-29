Run local, commit bb86b227f5d0d1474f9ec3cc33419f94213d3b6a, 2026-12-23T06:18:11Z (node v22.23.5, python 3.13.18)

PASS 17 / FAIL 0 / EXPECTED_DEFECT 1 / NOT_RUN 6

| Component | Check | Status | Tests | Version | Note |
|---|---|---|---|---|---|
| noct-desk | unit+regression(emulated) | PASS | 147 | bb86b22 |  |
| noct-desk | quality-policy | PASS | 46 | bb86b22 |  |
| noct-desk | gate-mutations | PASS | 29 | bb86b22 |  |
| noct-desk | budget-monitor | PASS | 4 | bb86b22 |  |
| noct-desk-deployed | own-tests(emulated) | PASS | 38 | d259a10 |  |
| audit-export | tests | PASS | 13 | 36a3eed |  |
| compute-mesh | tests | PASS | 31 | 9cc4e92 |  |
| blender-module | tests | PASS | 7 | f3c7604 |  |
| distribution-gate | tests | PASS | 12 | d80dcac |  |
| qc-hardening | tests | PASS | 16 | 8fa2213 |  |
| distribution-gate-fix | tests | PASS | 31 | 856832c |  |
| skill-deployer | tests | PASS | 8 | d4a648f |  |
| noct-desk | workerd+localD1 e2e+540 | PASS | 14 | bb86b22 |  |
| noct-desk | baseline comparison b6a0cca | PASS |  | bb86b22 | pure 90/4 ; overlay 93/11 ; candidate 104/0 |
| image-studio | local integration | PASS |  | 1e3b9fe | 100/100 passed |
| distribution-gate | missing file refused (PR #8 as is) | EXPECTED_DEFECT |  | d80dcac | approves a release whose file does not exist |
| distribution-gate-fix | missing file refused (R5.1 QB-03 branch) | PASS |  | 856832c |  |
| repository | secret pattern scan | PASS |  | bb86b22 | 0 hits |
| qc-hardening | real video file | NOT_RUN |  |  | no --video |
| project-files components | all | NOT_RUN |  |  | no --project-files |
| production-line | render integration | NOT_RUN |  |  | needs pycairo/Kokoro models and a long render |
| performance-lab | any | NOT_RUN |  |  | component does not exist |
| noct-desk | real Cloudflare D1 | NOT_RUN |  |  | OWNER APPROVAL REQUIRED: separate test database |
| noct-desk | real Telegram (this version) | NOT_RUN |  |  | OWNER APPROVAL REQUIRED: not deployed |
