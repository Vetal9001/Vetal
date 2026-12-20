---
name: fox-media-quality-control
description: Validate FOX MEDIA code changes, render outputs, technical video specifications, captions, audio, factual and rights evidence, and release gates. Use when testing the pipeline, reviewing a candidate export, or deciding whether an asset is ready for owner review.
---

# FOX MEDIA quality control

## Code and pipeline checks
1. Inspect the exact branch and commit under test.
2. Run focused unit tests, then regression tests; record exact commands and exit codes.
3. Run static compilation/lint checks that the repository actually defines.
4. Do not treat PR text or an agent's self-report as test evidence.
5. Record environment, dependency versions, logs, and artefact identifiers.

## Export verification
Inspect the actual rendered MP4, not just its script or render command. Verify:
- vertical 9:16, at least 1080×1920;
- H.264;
- video bitrate 12–20 Mbps;
- AAC 48 kHz;
- target 60 FPS with real frame cadence and no duplicate-frame masquerade;
- no freezes/stutter, valid A/V duration alignment;
- loudness and true peak within the configured QC gate;
- captions match final narration and remain readable/safe;
- scene changes and NOCT actions match the approved storyboard.

30 FPS requires explicit owner approval. If any measurement is unavailable, status is UNKNOWN, not PASS. A code/unit-test pass is not an export pass.

## Editorial and rights checks
- Editorial target ≥85/100.
- Verify material factual claims against the source ledger.
- Check privacy, defamation, copyright, music, footage, and asset provenance.
- Confirm platform-specific adaptation and required disclosures.
- Any material factual/legal/privacy/copyright concern blocks release.

## Status vocabulary
Use PASS, REVISION, FAIL, UNKNOWN, or QUARANTINED for gates. Report exact evidence and unresolved risks.
Never merge, deploy, publish, or bypass a gate without explicit owner approval.
