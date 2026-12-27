# DARK TRACE — publication and approval reconciliation

**Recorded:** 2026-12-27  
**Repository:** Vetal9001/Vetal  
**Canonical work branch:** `fox-media/launch-readiness-2026-12-27`

## 1. Verified channel identity

The connected read-only channel lookup returned:

- Channel: **DARK TRACE**
- Handle: `@noct.casefiles`
- Channel ID: `UCuuKJqdfF6CcQHqquf01SqA`
- Public video count: **6**
- Subscribers: **4**
- Lifetime views: **2,864**

These are the values returned by connected channel metadata at retrieval time. They are not YouTube Studio analytics and do not reveal per-video retention.

## 2. Historical publication approval — owner attestation

The owner clarified on 2026-12-27 that approvals for videos already published had in fact been granted; the approval records were simply omitted from GitHub.

Accordingly, historical published uploads must not be described as unapproved solely because the old GitHub registry has an empty/pending approval field. Their status is now represented as:

`OWNER_ATTESTED_APPROVAL_OMITTED_FROM_RECORD`

This is a retrospective owner attestation, not a contemporaneous approval event or cryptographic proof. It applies only to uploads already published before this attestation. It does **not** approve unpublished candidates, new edits, replacement exports, re-uploads, scheduling, or future publications.

## 3. Known published upload

One previously supplied video URL is known, but its membership in this connected channel is not independently cross-verified:

- **He Left Without His Coat**
- `https://youtube.com/shorts/pflysZlGzEc`
- Video ID: `pflysZlGzEc`

It is recorded as an owner-supplied URL in `fox-media-pipeline/publication_ledger.csv`. The ID is not counted as one of the channel's six public uploads until the channel upload list confirms membership, and it is not mapped to FM-001, FM-002 or FM-003.

## 4. Incomplete upload enumeration

The connected channel metadata reports six public videos, but the full upload list could not be retrieved in this pass: the vidIQ upload-list operation requires 5 credits and the connected account currently has zero. No paid call, plan change, or credit purchase was made.

Therefore the inventory is explicitly marked **PARTIAL**: one owner-supplied URL not yet cross-verified against the channel, and all six public upload IDs/titles/date stamps remain to be enumerated. Do not invent their identities or silently treat production-script IDs as YouTube video IDs.

## 5. Production registry is separate from historical publication ledger

The old registry mixed candidate assets, stale render metadata and publication state. It is now normalized:

- `registry.csv` contains production candidates only.
- `publication_ledger.csv` contains historical public uploads and their publication/approval evidence.
- FM-001 v4 is a script candidate with a provisional script-only editorial score of 85/100; no final MP4/QC evidence is currently linked.
- FM-002 remains in development; its previous v1 score of 77 does not establish a score for v2.
- FM-003 is a script candidate with a provisional script-only editorial score of 86/100; no final MP4/QC evidence is currently linked.
- All three candidate rows remain unpublished and require review of the exact final export before any new approval.

## 6. Contradictions resolved in this branch

1. Historical uploads are no longer conflated with unpublished production candidates.
2. Missing historical approval records are described as an omission, consistent with the owner's attestation.
3. Candidate approval remains pending per exact new file; no blanket approval is inferred.
4. The stale FM-001 registry claim of technical PASS and a missing MP4 path is removed from the candidate row.
5. The FM-001 v4 script-only score of 85 and FM-003 score of 86 are recorded as provisional editorial scores, not final video approvals.
6. FM-003 is added to the production registry.
7. The public channel identity and upload-count snapshot are recorded separately from internal project IDs.
8. The six-upload inventory is marked PARTIAL rather than falsely complete.

## 7. Remaining evidence task

The five remaining public upload IDs, titles, publish timestamps and public counters must be read from the channel's upload list and reconciled one-by-one against source scripts and actual export hashes. No upload may be mapped to FM-001/FM-002/FM-003 based on title similarity alone.

No channel changes, publication, deletion, merge, deployment, paid service, or new account action was performed.
