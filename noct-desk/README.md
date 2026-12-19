# NOCT Desk (DARK TRACE Telegram) — v0.1.5 (branch only, NOT deployed)

**Status:** v0.1.1 (commit d259a10) is deployed on Cloudflare Workers Free and posts to a private TEST channel (1 live publication, 2026-12-19). v0.1.2–v0.1.5 on this branch are NOT deployed: it fixes FM-SYS-001 finding NDX-01 (draft stuck in PUBLISHING after `/resolve pending` + re-approval) and hardens scheduling (NDX-02). Failure behaviour is still tested only in emulation.

## Changelog
- 0.1.5 (2026-12-19, FM-SYS-001-R4, audit verdict on R3): cron step 2b restores an unacknowledged Telegram proof (outbox SENT that no audit row / owner notice covers, e.g. after a late OK whose batch failed and only the SENT fallback was stored): audit `late_proof`, owner notice `late:<row>`, and a newer APPROVED/PUBLISHING version of that draft is held as UNKNOWN BEFORE scheduling (R3-01, R3-C1). A late refusal is `late_failure` and never marks a newer version FAILED (R3-C2). Harness: statement-level fault injection ('stmt'). Tests 77 -> 88 (test/r4.test.js) + real-D1 harness (test-d1/, not deployed) with 20 emulated smoke tests.
- 0.1.4 (2026-12-19, FM-SYS-001-R3, audit verdict on R2): every publication step now looks only at the publication row of the draft's CURRENT version (`cron:<id>:<version>`). A row of an older version is never sent (closed as FAILED "stale" if still PENDING), never used to mark the current version PUBLISHED, and never moves the current draft to UNKNOWN; the orphan guard ignores older rows (R2-P1-01). A Telegram answer that arrives after the row was declared UNKNOWN keeps the proof (SENT + message id), tells the owner, and holds a re-approved newer version as UNKNOWN instead of posting the same text twice. Tests 59 -> 77 (test/r3.test.js).
- 0.1.3 (2026-12-19, FM-SYS-001-R2, independent audit findings): an orphan PUBLISHING draft is classified by the record of its current version (none / UNKNOWN / FAILED) and the owner message never claims that nothing was sent (R2-01); recovery, UNKNOWN sweep and orphan guard write audit rows and owner notices only if the same transaction performs the transition, so two concurrent crons cannot duplicate them (R2-02, also fixes a pre-existing duplicate-audit race in the UNKNOWN sweep of d259a10); an id collision quotes what the existing record says (SENT with message id / UNKNOWN / FAILED) and never resends (R2-03); repeated recovery failures are retried until PUBLISHED, without resend or false alarms (R2-04). Tests 46 -> 59 (test/r2.test.js); harness gained `interleave` / `interleaveRead` to force worst-case ordering of two workers.
- 0.1.2 (2026-12-19, FM-SYS-001): `/resolve pending` bumps the draft version; cron inserts the publication row first and moves the draft to PUBLISHING only if that row was created; id collision or orphan PUBLISHING -> UNKNOWN + owner message; `/status` shows drafts being sent; preview/confirm name the target channel (NDX-06, optional var CHANNEL_LABEL); a post Telegram accepted is kept as SENT even if the state batch fails, and cron finishes it (NDX-03). Tests 38 -> 46.
- 0.1.1: channel id lookup by forwarded post, cron webhook registration in setup mode, no owner messages before OWNER_USER_ID.
Design: `FM-TG-SECURITY-001 v1.2` (project files, fox-media/telegram/).

## What it does
Owner sends the exact post text to the bot in a private chat → bot shows a preview with Approve / Reject →
Approve asks Confirm / Cancel → after Confirm the Cron publishes it to `CHANNEL_ID`. Nothing is ever published
without two owner taps. Failures end as a visible omission (UNKNOWN / FAILED / DEAD), never a duplicate.

Owner commands: `/status`, `/pause`, `/resume`, `/reconcile` (after a D1 restore), `/resolve <id> published|pending`.

## Setup helpers (only while `SETUP_MODE=true`)
- `/whoami` in a private chat with the bot → your Telegram user id.
- Forward any post from a channel to the bot → the channel id (the title is not stored).
- With `WEBHOOK_URL` set, the cron calls `getWebhookInfo` each minute and `setWebhook` (with `secret_token`) if the URL differs. Result is kept in `settings.webhook_setup`. `/setup?key=` still works for manual registration.

## Files
- `src/desk.js` — logic: inbox → atomic D1 batch with marker → outbox (SAFE_REPEAT / ONCE), cron, audit chain, `verifyLog`.
- `src/index.js` — Worker entry (`/telegram` webhook, `/setup` only while `SETUP_MODE=true`).
- `schema.sql` — D1 schema. `wrangler.toml` — config template, no secrets.
- `test/` — harness (node:sqlite emulates D1, fake Telegram client) and 59 tests (desk.test.js + r2.test.js); last run in `test/RESULTS.txt`.

## Run tests
`npm test` (Node 22+, no dependencies).

## Known limits of the tests
- D1 is emulated with SQLite in Node; real D1 behaviour (batch transaction, limits, latency) is NOT exercised.
- Telegram responses are faked; real error codes and the callback_data limit are not verified.
- CPU time per invocation (Workers Free 10 ms) is not measured.
- Concurrency is approximated inside one Node process.

## Secrets
Never commit secrets: this repository is public. `BOT_TOKEN`, `WEBHOOK_SECRET`, `HMAC_KEY`, `SETUP_KEY` are Worker secrets.
