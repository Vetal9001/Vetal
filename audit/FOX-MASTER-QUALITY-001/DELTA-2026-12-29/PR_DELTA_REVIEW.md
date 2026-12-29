# PR-DELTA (PR 16, PR 18)

- Finding ID: PR-DELTA (PR 16, PR 18)
- Claim checked: What the two PRs change and whether they are safe.
- Method: Read the diffs; run the suite (PR 16); reproduce one defect (PR 18).
- Evidence class: LOCAL + AUTHOR (the reviewer is also the code author, so this is not independent)
- Source: git
- Collected (UTC): 2026-12-29T09:40Z
- Commit / deployment: PR16 143fa12..f7aa777; PR18 f957d91..2586918 (source files)
- Command / endpoint: git diff; node --test
- File SHA-256: see SHA256SUMS
- Proposed status (not closed): **no finding closed**

## PR 16 (f7aa777) — 27 files, +2363/-26
- Runtime code: `d1_budget.js` exposes limit and remaining; `desk.js` stops starting new work when fewer than 8 D1 calls remain. The live bundle already contains this reserve, so merging changes nothing in production.
- Workflow: `release-gate-base.yml` fetch URL fixed, NUL separated file list, no rename detection.
- Policy: `base_gate.py` protects .npmrc, node_modules, package files, wrangler config and tools; mutation gate extended (29/29 caught).
- Register: FQ-05, QB-02, QB-04, NF-01 states moved to FIXED_NOT_VERIFIED by the change itself. QB-04's remaining_risks text there is outdated (a required check exists now).
- Not directly a fix: real-D1 harness and raw results, scorecard, rollout and sign-off drafts.
- Not reviewed independently. PR base is not master.

## PR 18 (2586918, live) — NOCT Desk 2.0–2.3
Its source diff is +841/-113 in 11 files; no new automated publication without an owner tap was found in the reading.
| Area | Observation |
|---|---|
| Planned posts | preview first; approval after the planned time goes to the next 18:00, not "now" |
| Polls | channel polls are anonymous; answer post stays HELD until the poll is published |
| Video | stored in D1, served from /media/db-* |
| Approve all | tap is bound to a hash of ids and times; up to 10 |
| Errors | retries and owner notice kept; summary and video watch failures are swallowed |
| Repeated callbacks | update_id intake and one-time nonce |
| Concurrency / D1 | conditional statements in one batch; 540 local rounds pass |
| Telegram delivery | ONCE rows, no automatic resend after unknown result |

Emulated tests pass; real Telegram and real D1 behaviour of these paths is UNVERIFIED.

## New defects found
1. **P2, reproduced:** "cancel" in the queue lowercases the draft id (channel.js, queueScreen), so an id with capitals (new-video announcements `yt...` normally have them) is not cancelled and **will still be published**. The queued posts today have lowercase ids. raw/queue_cancel_repro.txt.
2. **P2:** an approval is not bound to the content (no hash stored).
3. **P3, read only:** /media/db-* needs no authorisation, so a file with a guessable name can be fetched before publication.
