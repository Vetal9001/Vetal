# QB-02

- Finding ID: QB-02
- Claim checked: The publication registry is complete and reliable.
- Method: Check every record; compare with the publish journal and the bot database (SELECT only).
- Evidence class: API + AUTHOR
- Source: PUBLICATION_REGISTRY.md (f7aa777), public pages, D1, project publish/PUBLISHED.json
- Collected (UTC): 2026-12-29T09:40Z
- Commit / deployment: D1 noct-desk; f7aa777
- Command / endpoint: curl t.me/s/noct91 and oEmbed; SELECT on drafts, audit_log
- File SHA-256: see SHA256SUMS
- Proposed status (not closed): **OPEN (proposed downgrade)**

## Records
| Record | Now | Group |
|---|---|---|
| youtube.com/shorts/IpZvyylMyDA | oEmbed 200, title says AI-generated | retroactive |
| tiktok.com/.../7722254901275004162 | oEmbed 200, AI label not checked | retroactive |
| t.me/noct91/17 | **gone** from public page (removed 28.12 at owner request) | retroactive |
| t.me/noct91/18 | visible | retroactive |
| t.me/noct91/19 | **gone** (removed 28.12 at owner request) | retroactive |

Times and platforms are as written in the registry; they were not re-derived from the platforms. No record has a file SHA-256 or an approval ID. None was added after the fact.

- A. Retroactive: all 5.
- B. Contemporaneous evidence: none in the registry.
- C. Confirmed approval chain: none in the registry.

Public Telegram ids visible now: 1, 18, 21, 26, 33, 36, 38, 39, 40.

## Completeness
- The registry has 5 records. The project publish journal (AUTHOR) lists 16 video entries, and the channel has had later posts. **Incomplete.**
- Nothing writes to the registry automatically.

## What the bot itself records (raw/d1_audit_log_readonly.txt)
- audit_log: 148 rows, hash chain recomputed with 0 mismatches.
- 19 of 20 published drafts have an approval row (not tgwelcome3). Written before sending, but **without a hash of the text or file**.
- 9 of 11 queued drafts have **no approval row**: they were inserted straight into the database by the executor after the owner approved them in the project chat (AUTHOR, not independent).
