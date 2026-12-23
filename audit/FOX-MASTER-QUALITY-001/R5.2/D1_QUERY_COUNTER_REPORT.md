# D1_QUERY_COUNTER_REPORT — R5.2

## Counting rules

Cloudflare D1 Free limit: 50 query API calls per Worker invocation. Production guard: 45.

| Operation | API invocation count | Secondary metric |
|---|---:|---|
| `.prepare().first()` | 1 | — |
| `.prepare().all()` | 1 | returned rows |
| `.prepare().run()` | 1 | affected rows |
| `.prepare().raw()` | 1 | returned rows |
| `.exec()` | 1 | SQL statements are secondary |
| `db.batch([...])` | **1** | number of SQL statements in batch |

A call to `.prepare()` or `.bind()` alone does not execute a D1 query.

## Production enforcement

`noct-desk/src/d1_budget.js` is applied in `noct-desk/src/index.js` to each Worker request/scheduled invocation.

- Hard ceiling: 45 D1 API calls.
- 46th attempted call is refused before reaching D1.
- `batchStatements` is recorded separately and does not inflate API invocation count.
- D1 budget errors are fail-closed; they do not retry an uncertain Telegram publication automatically.
- Cron bounds: inbox 1, publications 2, outbox 8 per drain pass.

## Measured local results

| Scenario | D1 API calls | Result |
|---|---:|---|
| Idle cron | 12 | PASS |
| 1 approved publication | 20 | PASS |
| 2 approved publications | 28 | PASS |
| 3 approved drafts queued | 28 | PASS; max 2 processed |
| 4 approved drafts queued | 28 | PASS; max 2 processed |
| 5 approved drafts queued | 28 | PASS; max 2 processed |
| 20-item inbox backlog, one cron invocation | 20 | PASS; one item processed |
| Mixed 20-item inbox backlog + 5 approved drafts | 36 | PASS |
| Production wrapper boundary | 45 accepted; call 46 refused | PASS |

These counts are from the emulated D1 counter tests. The wrapper's behavior was additionally exercised in workerd with local D1.

## CI evidence

- NOCT Desk unit/regression: 145/145 PASS (run 51212866603).
- Workerd + local D1 end-to-end: 13/13 PASS (run 51212866603).
- Concurrency harness: 540/540 rounds PASS in 68 seconds; local D1 meta totals 92,123 rows read and 21,495 written (run 51212866603).
- FOX quality suite: tests job PASS; full suite summary 17 PASS / 0 FAIL / 1 EXPECTED_DEFECT / 6 NOT_RUN.

The 540-round concurrency harness is a local stress test of idempotency/concurrency. It is not used as a per-Worker-invocation query-count measurement; per-invocation D1 limits are measured separately by the production wrapper tests.

## Limitations

- No remote Cloudflare D1 was created or queried.
- No production Worker was changed.
- No real Telegram publication was performed; Telegram is stubbed in local tests.
- Production remains on `d259a10`.
- NF-01 status: `FIXED_NOT_VERIFIED` pending approved real-D1 validation and production rollout.
