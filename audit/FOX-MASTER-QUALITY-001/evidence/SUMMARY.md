Run 51160092114, commit 553d8fc76d8dc68222327bff460b7d5555a2f7bd, 2026-12-22T20:23:16Z (node v22.24.0, python 3.12.16)

PASS 16 / FAIL 0 / EXPECTED_DEFECT 1 / NOT_RUN 6

| Component | Check | Status | Tests | Version | Note |
|---|---|---|---|---|---|
| noct-desk | unit+regression(emulated) | PASS | 131 | 553d8fc |  |
| noct-desk | quality-policy | PASS | 8 | 553d8fc |  |
| noct-desk | budget-monitor | PASS | 4 | 553d8fc |  |
| noct-desk-deployed | own-tests(emulated) | PASS | 38 | d259a10 |  |
| audit-export | tests | PASS | 13 | 0a22e48 |  |
| compute-mesh | tests | PASS | 31 | 9cc4e92 |  |
| blender-module | tests | PASS | 7 | f3c7604 |  |
| distribution-gate | tests | PASS | 12 | d80dcac |  |
| qc-hardening | tests | PASS | 16 | 8fa2213 |  |
| distribution-gate-fix | tests | PASS | 24 | 968278b |  |
| skill-deployer | tests | PASS | 8 | d4a648f |  |
| noct-desk | workerd+localD1 e2e+540 | PASS | 14 | 553d8fc |  |
| noct-desk | baseline comparison b6a0cca | PASS |  | 553d8fc | pure 90/4 ; overlay 93/11 ; candidate 104/0 |
| image-studio | local integration | PASS |  | 1e3b9fe | 100/100 passed |
| distribution-gate | missing file refused (PR #8 as is) | EXPECTED_DEFECT |  | d80dcac | approves a release whose file does not exist |
| distribution-gate-fix | missing file refused (fix branch, PR #12) | PASS |  | 968278b |  |
| repository | secret pattern scan | PASS |  | 553d8fc | 0 hits |
| qc-hardening | real video file | NOT_RUN |  |  | no --video |
| project-files components | all | NOT_RUN |  |  | no --project-files |
| production-line | render integration | NOT_RUN |  |  | needs pycairo/Kokoro models and a long render |
| performance-lab | any | NOT_RUN |  |  | component does not exist |
| noct-desk | real Cloudflare D1 | NOT_RUN |  |  | OWNER APPROVAL REQUIRED: separate test database |
| noct-desk | real Telegram (this version) | NOT_RUN |  |  | OWNER APPROVAL REQUIRED: not deployed |
