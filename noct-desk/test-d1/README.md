# Real-D1 test harness (FM-SYS-001 R2-P1-02 / R3-C4) — NOT DEPLOYED

Runs only with the owner's separate permission, as a separate Worker (`noct-desk-r3-harness`) bound to a separate,
new test database (`noct-desk-r3-test`). Never bind the production D1 (73250067-…). No Telegram token: a stub logs calls.

- `worker.js` — each cron event runs up to ROUNDS_PER_RUN rounds: wipe test tables, set up one scenario, run N `cron()`
  calls concurrently (they interleave at every D1 round trip), check invariants, store a row in `results`.
- Scenarios D1 (SENT+PUBLISHING), D2 (UNKNOWN sweep), D3 (orphan), D4 (all three at once + random 0–200 ms delay before
  every batch), D5 (collision), D8 (unacknowledged late proof); N = 2, 5, 10; 30 rounds each = 540 rounds.
  D6 (double Confirm through the webhook) and D7 (old-version matrix) stay emulation-only in this version.
- Budget: the Worker stops itself at 25 000 rows written / 1.5 M rows read per UTC day (hard stop 30 000 / 2 M), counted
  from D1 meta. The operator also watches the ACCOUNT total (D1 limits are per account and shared with the production
  Desk) through the read-only Cloudflare GraphQL analytics, and stops the run if the account day total reaches
  60 000 rows written or 3 M rows read.
- `smoke.test.js` — runs the harness logic on the node:sqlite emulation (proves the harness works, not D1).
- `harness_schema.sql` — extra tables for the test database only.
