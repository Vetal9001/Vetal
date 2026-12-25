# NOCT Desk (DARK TRACE Telegram) — v0.2.0

**Status: v0.2.0 is live since 2026-12-22. Checked on the real channel: avatar, title and description change, removal of service lines. Not yet checked there: panel buttons, pin, unpin, delete, auto mode.**
Design: `FM-TG-SECURITY-001 v1.2` (project files, fox-media/telegram/).

## Version 2.0 (branch claude/desk-v2, NOT deployed)
Built on the live v0.2.0, plus the audit fixes (D1 call budget, late-proof recovery, bounded Telegram calls, indexes) and:
- a photo with a caption sent to the bot becomes a photo post (Telegram `file_id`, no deploy); albums are refused;
- bold, italic, links and quotes of the owner's message are kept (HTML);
- after Approve: publish now, today 18:00 or tomorrow 18:00 (Prague); `/panel` → queue, cancel;
- owner-facing replies are in Russian;
- planned posts (status PLANNED, `publish_at`) get one preview and one-tap approval; pictures live in the `media` table (`migrations/0003_media.sql`);
- a new YouTube video (var `YOUTUBE_CHANNEL_ID`) becomes a preview for approval.

Deploy needs `migrations/0002_indexes.sql` applied to the database once.

## Version 2.1 (stage 2, NOT deployed)
- `/panel` → «📊 Сводка», and once a week (Sunday 19:00 Prague): subscribers, views of the latest posts (read from the public page `t.me/s/<channel>`; the Bot API has no views), votes of the latest poll, the queue;
- polls: `/poll` + lines, or a Telegram poll sent to the bot; anonymous, same approval as any post;
- an answer post: mark the right option with `*` (and explain with `=` lines); after the poll is published the bot offers the answer for the next day 18:00;
- `/stats` and `/queue` without opening the panel;
- «📋 Все на одобрение» (`/all`): one list of everything that waits, with «Принять все» and «Отклонить все» (asks first);
- video posts: a video sent to the bot, or a short stored clip (`video:db-*.mp4` in the `media` table);
- rubrics: `/case`, `/fact`, `/update` + lines become a formatted post (`/templates`).

No database migration and no new settings (new draft status `HELD`).

## What it does
Owner sends the exact post text to the bot in a private chat → bot shows a preview with Approve / Reject →
Approve asks Confirm / Cancel → after Confirm the Cron publishes it to `CHANNEL_ID`. Nothing is ever published
without two owner taps. Failures end as a visible omission (UNKNOWN / FAILED / DEAD), never a duplicate.

Owner commands: `/panel`, `/status`, `/pause`, `/resume`, `/reconcile` (after a D1 restore), `/resolve <id> published|pending`.

## Channel control and seasonal design (v0.2.0)
`/panel` opens a button menu for the owner (texts in Russian): subscribers, bot rights, design, recent posts, pause.
- **Design:** `THEMES` in `src/channel.js` holds base, New Year (22.12-07.01), winter (08.01-29.02) and Halloween (15.10-02.11), Prague dates.
  A theme changes the channel avatar, the mark in the title, the first line of the description and the mark after `— NOCT` in new text drafts.
  The base title and description are saved before the first change and restored by the base theme.
- **Season change:** from 08:00 UTC the cron sends one preview with a button. The optional auto mode applies seasons without asking.
- **Posts:** pin, unpin, delete, each after a confirmation. `/pause` holds every change in the channel, not only posts.
- **Watch:** every 15 min the title, description and avatar are compared with the last check; changes made outside the bot are reported.
- Service lines ("photo changed", "pinned") are deleted from the channel.
- Not possible through the Bot API: channel wallpaper, name colour, emoji status. They also need channel boosts.

Deploy notes: `node tools/build-media.mjs DIR OUT` builds `media.js` with the season avatars. The webhook must be registered again for
`channel_post` updates: deploy with `SETUP_MODE=true`, wait for `settings.webhook_setup`, then deploy with `false`.

## Setup helpers (only while `SETUP_MODE=true`)
- `/whoami` in a private chat with the bot → your Telegram user id.
- Forward any post from a channel to the bot → the channel id (the title is not stored).
- With `WEBHOOK_URL` set, the cron calls `getWebhookInfo` each minute and `setWebhook` (with `secret_token`) if the URL differs. Result is kept in `settings.webhook_setup`. `/setup?key=` still works for manual registration.

## Files
- `src/desk.js` — logic: inbox → atomic D1 batch with marker → outbox (SAFE_REPEAT / ONCE), cron, audit chain, `verifyLog`.
- `src/index.js` — Worker entry (`/telegram` webhook, `/setup` only while `SETUP_MODE=true`).
- `schema.sql` — D1 schema. `wrangler.toml` — config template, no secrets.
- `test/` — harness (node:sqlite emulates D1, fake Telegram client) and tests; `test/RESULTS.txt` is the v0.1.1 run.

## Run tests
`npm test` (Node 22+, no dependencies).

## Known limits of the tests
- D1 is emulated with SQLite in Node; real D1 behaviour (batch transaction, limits, latency) is NOT exercised.
- Telegram responses are faked; real error codes and the callback_data limit are not verified.
- CPU time per invocation (Workers Free 10 ms) is not measured.
- Concurrency is approximated inside one Node process.

## Secrets
Never commit secrets: this repository is public. `BOT_TOKEN`, `WEBHOOK_SECRET`, `HMAC_KEY`, `SETUP_KEY` are Worker secrets.
