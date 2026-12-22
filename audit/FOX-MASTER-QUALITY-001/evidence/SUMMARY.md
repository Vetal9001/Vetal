# FOX quality run 2026-12-21T23:05:04Z (node v22.23.5, python 3.13.18)
PASS 16 / FAIL 1 / NOT_RUN 4

| Component | Check | Status | Tests | Version | Note |
|---|---|---|---|---|---|
| noct-desk | unit+regression(emulated) | PASS | 126 | a2df920 |  |
| noct-desk | budget-monitor | PASS | 4 | a2df920 |  |
| noct-desk-deployed | own-tests(emulated) | PASS | 38 | d259a10 |  |
| audit-export | tests | PASS | 12 | f6618a3 |  |
| compute-mesh | tests | PASS | 31 | 9cc4e92 |  |
| blender-module | tests | PASS | 7 | f3c7604 |  |
| distribution-gate | tests | PASS | 12 | d80dcac |  |
| qc-hardening | tests | PASS | 16 | 8fa2213 |  |
| skill-deployer | tests | PASS | 8 | d4a648f |  |
| noct-desk | workerd+localD1 e2e+540 | PASS | 14 | a2df920 |  |
| image-studio | local integration | PASS |  | 1e3b9fe | 100/100 passed |
| distribution-gate | PROBE missing file rejected | FAIL |  | d80dcac | approves a file that does not exist; approval is not bound to file bytes |
| qc-hardening | real video file | PASS |  | 8fa2213 | FM-001.mp4 sha256=e591174807adb283 |
| watchdog-min | tests | PASS | 22 | file-sha256 1ad35ed4379c | NOT in git |
| production-line | unit tests (no render) | PASS |  | file-sha256 e175d7133fed | NOT in git |
| architecture | schema examples | PASS |  | file-sha256 180f22b55638 | NOT in git |
| trend-radar | retro reproducible | PASS |  | file-sha256 97a32bbb6980 | NOT in git |
| production-line | render integration | NOT_RUN |  |  | needs pycairo/Kokoro models and a long render |
| performance-lab | any | NOT_RUN |  |  | component does not exist |
| noct-desk | real Cloudflare D1 | NOT_RUN |  |  | needs owner permission for a separate test database |
| noct-desk | real Telegram (this version) | NOT_RUN |  |  | not deployed |
