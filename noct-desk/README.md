# NOCT Desk (DARK TRACE Telegram) — v0.1.2 (branch only, NOT deployed)

**Status:** v0.1.1 (commit d259a10) is deployed on Cloudflare Workers Free and posts to a private TEST channel (1 live publication, 2026-12-19). v0.1.2 on this branch is NOT deployed: it fixes FM-SYS-001 finding NDX-01 (draft stuck in PUBLISHING after `/resolve pending` + re-approval) and hardens scheduling (NDX-02). Failure behaviour is still tested only in emulation.

## Changelog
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
- `test/` — harness (node:sqlite emulates D1, fake Telegram client) and 46 tests; last run in `test/RESULTS.txt`.

## Run tests
`npm test` (Node 22+, no dependencies).

## Known limits of the tests
- D1 is emulated with SQLite in Node; real D1 behaviour (batch transaction, limits, latency) is NOT exercised.
- Telegram responses are faked; real error codes and the callback_data limit are not verified.
- CPU time per invocation (Workers Free 10 ms) is not measured.
- Concurrency is approximated inside one Node process.

## Secrets
Never commit secrets: this repository is public. `BOT_TOKEN`, `WEBHOOK_SECRET`, `HMAC_KEY`, `SETUP_KEY` are Worker secrets.
