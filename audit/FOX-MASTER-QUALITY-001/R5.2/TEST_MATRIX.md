# TEST_MATRIX — R5.2

| Test group | Result | Evidence |
|---|---:|---|
| FOX quality component checks | 17 PASS / 0 FAIL | GitHub Actions run 51212045045 |
| EXPECTED_DEFECT | 1 | Existing known baseline defect; not counted as PASS |
| NOT_RUN | 6 | Remote/production/owner-approved checks |
| Quality policy + workflow unit tests | 42/42 PASS | quality-policy suite |
| Mutation tests | 25/25 CAUGHT | MUTATION_REPORT |
| NOCT Desk unit/regression | 145/145 PASS | Run 51212866603 |
| Workerd + local D1 end-to-end | 13/13 PASS | Run 51212045156 |
| Local concurrency harness | 540/540 PASS | Run 51212045156 |
| Production D1 / real Telegram | NOT_RUN | Owner approval required |
| Default-branch execution of new base gate | NOT_RUN | Workflow not installed on default branch |
| Production Worker / render | NOT_RUN | No deploy or render performed |

## Interpretation

All executed local test groups passed. The one EXPECTED_DEFECT remains a blocking finding and is not converted into PASS. Six NOT_RUN items remain unverified. The release gate is still BLOCKED.
