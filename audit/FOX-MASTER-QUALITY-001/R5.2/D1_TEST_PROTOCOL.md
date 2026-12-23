# D1_TEST_PROTOCOL — R5.2

## Purpose

Validate D1 invocation counting and bounded NOCT Desk work without creating remote resources or touching production.

## Local checks completed

1. Unit/regression suite using emulated D1 and fake Telegram.
2. Production D1 wrapper tests: single calls count once; `batch()` counts once; call 46 is refused with a hard ceiling of 45.
3. Workerd + local D1 end-to-end suite: 13/13 checks.
4. Local concurrency harness: 540/540 rounds.
5. Mixed-load counter test: 20 inbox updates queued plus five approved drafts; one cron invocation processes bounded work and uses 36 D1 API calls.

## Production guard

- Free plan API limit: 50 queries per Worker invocation.
- Application hard ceiling: 45.
- Inbox processing: max 1 item per cron invocation.
- Publication scheduling: max 2 drafts per cron invocation.
- Outbox draining: max 8 rows per drain pass.
- `db.batch()` is one D1 API invocation, regardless of statements within the batch.

## Real D1 protocol — NOT RUN

Requires separate owner approval before any remote operation.

When approved:
1. Use a new isolated D1 database with synthetic data only.
2. Do not bind it to the production Worker.
3. Do not use production Telegram credentials or publish to a real channel.
4. Verify the per-invocation counter at 44, 45, and attempted 46 calls.
5. Verify batch count separately from SQL statement count.
6. Test mixed backlog, retries, and concurrent cron invocations.
7. Export logs and row-level before/after evidence.
8. Delete the isolated database only after owner confirmation; never auto-create or auto-delete remote resources.

## Explicit non-actions

No remote D1, Worker, migration, production data, Telegram send, credentials, or deployment was changed in R5.2.
