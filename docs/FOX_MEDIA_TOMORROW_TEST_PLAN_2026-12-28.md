# DARK TRACE — 28 December 2026 two-video test plan

## Objective
Prepare two candidate Shorts for owner review on 28 December:
- FM-001 v4 candidate — Dyatlov Pass: existing editorial candidate; render with its matching 10-scene storyboard module.
- FM-003 v1 — D.B. Cooper ransom discovery: new evidence-led candidate with original procedural visuals.

This is a test-and-review target, not a promise of publication. The owner has clarified that approvals for videos already published were granted but omitted from GitHub records; that historical attestation is captured in the separate publication ledger. It does not approve these new candidate MP4s. Each exact new final MP4 still requires its own owner approval before upload.

## Why these two
FM-001 is the most developed existing DARK TRACE story. FM-003 applies the current VIRAL DNA evidence-object mechanism: an eight-year-old's 1980 discovery of deteriorated ransom bills, with serial numbers matching the 1971 D.B. Cooper ransom. The FBI confirms the match; the money does not establish whether Cooper survived.

FM-003 primary sources:
- FBI case summary: https://www.fbi.gov/history/cases-and-criminals/db-cooper-hijacking
- FBI ticket artifact: https://www.fbi.gov/history/artifacts/d-b-cooper-plane-ticket
- FBI Vault archive: https://vault.fbi.gov/D-B-Cooper%20/D.B.%20Cooper%20Part%2077/at_download/file#page=136

## Production target
- 9:16, 1080x1920, native 60 FPS.
- H.264, 12–20 Mbps; AAC 48 kHz.
- 15–90 seconds; no frame duplication, stutter, or freeze.
- Audio -16 to -12 LUFS, true peak <= -1 dBFS.
- Word-level captions checked against the rendered voice track.
- Original procedural illustrations only; no unlicensed third-party footage.
- Do not use legacy DT-01 / OBSERVER character prompts. Current NOCT character model is not yet integrated into this renderer; do not insert an unapproved stand-in.

## How to run
Use the repository's GitHub Actions workflow named DARK TRACE — render two launch candidates. It supports both automatic runs on relevant candidate/renderer changes and manual dispatch. It provisions the public, open-licence renderer dependencies on an ephemeral public GitHub runner, renders selected candidates, runs technical QC, and uploads MP4 + QC + contact sheet artifacts. It does not publish to YouTube or TikTok.

The workflow has a bounded timeout and no secrets, tokens, API keys, paid services, or external publishing integrations. It only renders and uploads review artifacts; it never publishes or schedules.

## Release gates
1. Inspect both MP4s on a phone with sound.
2. Check the first 1–2 seconds, visual legibility, narration pronunciation, caption synchronization, pacing and ending.
3. Confirm the final MP4 SHA-256 and QC report.
4. Score each script/video independently; minimum editorial score 85/100.
5. Owner explicitly approves each exact video version.
6. Only then may the user publish. No automatic posting or scheduling is enabled.

## Latest render attempt
The first render attempt failed before producing either MP4: the alignment test used a nonexistent helper name, and Pillow could not open the downloaded Oswald font. The test references have been corrected. The setup now uses a pinned static Oswald Bold TTF (the scenes request Bold only) and validates both fonts through Pillow before scene import. The first retry was cancelled before a job started when superseded in the pending concurrency slot; the latest retry is pending. No render success is claimed.

## Known caveat
The master registry contained stale export evidence and omitted FM-003. The launch branch now records FM-001 v4, FM-002 and FM-003 as separate production candidates; historical uploads are tracked in publication_ledger.csv. Do not mark any candidate PASS or overwrite FM-001 v3 merely because a workflow completed. Update candidate rows only after the actual artifact is inspected and the exact-file approval is recorded.
