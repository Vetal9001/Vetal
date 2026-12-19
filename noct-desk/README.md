# NOCT Desk (DARK TRACE Telegram) — v0.1.1

**Status: CODE + LOCAL EMULATED TESTS ONLY. Not deployed. Not tested on Cloudflare D1 or the real Telegram Bot API.**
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
- `test/` — harness (node:sqlite emulates D1, fake Telegram client) and 33 tests; last run in `test/RESULTS.txt`.

## Run tests
`npm test` (Node 22+, no dependencies).

## Known limits of the tests
- D1 is emulated with SQLite in Node; real D1 behaviour (batch transaction, limits, latency) is NOT exercised.
- Telegram responses are faked; real error codes and the callback_data limit are not verified.
- CPU time per invocation (Workers Free 10 ms) is not measured.
- Concurrency is approximated inside one Node process.

## Secrets
Never commit secrets: this repository is public. `BOT_TOKEN`, `WEBHOOK_SECRET`, `HMAC_KEY`, `SETUP_KEY` are Worker secrets.
