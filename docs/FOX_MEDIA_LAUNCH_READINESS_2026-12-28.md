# FOX MEDIA — Launch Readiness Audit

**Audit date:** 2026-12-27  
**Target launch date:** 2026-12-28  
**Scope:** repository-backed production materials, renderer dependencies, release gates, and evidence available in the connected Library.  
**Budget:** 0 EUR. No publication, merge, deployment, account mutation, or paid action is performed by this audit.

## Executive verdict

**NOT READY for two new candidate uploads on 2026-12-28 until final exports pass review.** This does not mean historical channel uploads lacked approval: the owner has attested that approvals for already-published videos were granted but omitted from GitHub records. Historical publication records are tracked separately from new candidate release gates.

This is an evidence verdict, not a judgment that the channel or scripts are unusable. A controlled launch can proceed only after one candidate passes the gates below and the owner explicitly approves publication.

## 1. Material inventory

| ID / material | What exists | Current gate | Decision |
|---|---|---|---|
| FM-001 — The Dyatlov Pass Incident | English JSON script v3; 11 procedural storyboard scenes; source list; caption/post metadata; 60 FPS INK NOIR renderer. A separate 10-beat v4 editorial candidate exists at `fox-media-pipeline/scripts/candidates/FM-001_v4_candidate.json`; it has a provisional script-only score of 85/100, but no final MP4 or video-level QC. | The prior master registry mixed stale v4 render metadata (including a PASS and path not present in the audited tree) with the v3 score of 82. The launch branch normalizes FM-001 v4 as a script candidate only: score 85/100 provisional, render/QC unknown, unpublished, and approval pending for the exact final file. | **HOLD / REVISION.** Best-developed candidate, but not release-ready. Verify claims, resolve current NOCT staging policy without using legacy character assets, render and inspect the actual MP4. Do not overwrite the v3 master script until the candidate passes review. |
| FM-002 — The Somerton Man | English JSON script v2; 13 narration beats; source notes; caption/title/hashtag metadata | Registry records v2 in development, visuals pending, and a previous v1 score of 77; v2 has not been re-scored, and no render/QC evidence exists. | **HOLD / DEVELOPMENT.** Not one of the two launch candidates; visuals, factual review and a new editorial score are still required. |
| Russian draft variants | FM-001 and FM-002 Russian draft JSON files and English v1 variants are tracked | Not release candidates; versions and localization require reconciliation against current English master and claim ledger. | **REFERENCE ONLY.** |
| Procedural illustration assets | `ink.py`, `fm001_scenes.py` and the FM-003 scene module create original drawn scenes; the launch branch adds dedicated storyboard modules for FM-001 v4 and FM-003 | Renderer dependencies and actual visual QC remain unresolved. The FM-001 storyboard is not evidence of NOCT character animation. | **REUSABLE SOURCE CODE**, not a finished video. |
| NOCT character documents / Skills | Existing in open PR #6 branch, not in master; design docs contain older character language that must be checked against the latest owner-approved canon. | PR #6 is open and unmerged. Some design wording predates the latest no-clothing / current NOCT canon. | **DO NOT IMPORT BLINDLY.** Reconcile canon before use. |
| Library video candidates | Two hashed MP4s inspected by metadata and sampled frames: unrelated third-party videos (one about voiceover pricing/tools, one talking-head marketing clip). A separate MP4 is a ROBOCOP/Hugging Face tutorial. | None is a DARK TRACE episode or approved project footage. | **DO NOT USE IN DARK TRACE.** |
| Owner reference video `IMG_7227.mp4` | Owner-provided performance reference retained in Library | Reference-only permission; not publication footage and not permission for external upload. | **REFERENCE ONLY.** |
| Library NOCT/fox images | Several candidate PNGs exist in Library | Prior audit found candidate details inconsistent with / not confirmed against current NOCT canon. | **QUARANTINE pending owner approval.** |

## 2. Renderer and dependency audit

### Preferred path

Use `fox_ink_render.py` as the candidate canonical renderer for the FM-001 illustrated pipeline, because it uses the Kokoro timing path and attempts forced alignment against the final mixed audio. Do not treat this as an approved permanent renderer decision until a reproducible export and comparison are completed.

`fox_render.py` is a separate implementation and estimates word timings from text weights. It is not equivalent to the INK renderer. Avoid switching between them silently.

### Confirmed blockers in the master setup

- `fox_ink_render.py` invokes FFmpeg for audio conversion and encoding; `fox_qc.py` requires both `ffmpeg` and `ffprobe`.
- `fox_ink_render.py` calls `align_lines()`, which imports PocketSphinx. The master `setup.sh` does not install PocketSphinx. PR #6 contains a proposed setup correction, but that PR is unmerged.
- `ink.py` hardcodes fonts under `/mnt/project-files/fox-media/brand/fonts/`; those fonts are not present in the audited master tree.
- FM-001 scene 2 reads `/tmp/geo/land50.geojson`; the master setup comments mention this file but do not provision or validate it.
- The master setup script installs Python packages and downloads Kokoro model files, but does not provide a complete preflight for FFmpeg, FFprobe, fonts, Natural Earth data, or model integrity.
- The render command in the pipeline README uses a relative scene-module path; the working directory and Python module path must be made explicit in a reproducible runbook.

These are launch blockers until the exact execution environment passes a no-billing preflight. Do not silently substitute fonts, geo data, renderer, or frame rate.

## 3. Release gate

A video is eligible for owner review only when every item below is true:

1. One immutable script version is linked to the export.
2. Every material factual claim has a source and an allowed wording; disputed explanations remain labelled as such.
3. Editorial score is >=85/100.
4. Character, art direction, asset provenance, privacy and rights checks pass.
5. The final MP4 exists and is linked in the registry.
6. Independent technical QC of that exact MP4 passes: vertical 9:16, >=1080x1920, H.264, 12–20 Mbps, AAC 48 kHz, real 60 FPS, no freeze/stutter, A/V duration difference <=50 ms, loudness -16..-12 LUFS and true peak <=-1 dBFS.
7. Captions are checked against the final narration, not merely estimated from the script.
8. Owner approval is recorded for the exact candidate/version.
9. Platform-specific title, caption, metadata and CTA are prepared; no cross-platform crop is represented as native adaptation.
10. Publication remains a separate owner-authorized action.

Unknown or missing evidence means BLOCKED, never PASS.

## 4. Tomorrow's minimum viable operating format

Do not start a volume target before one repeatable production cycle is verified.

- Select one candidate only after editorial and factual revision.
- Run the renderer in a known, reproducible environment with all dependencies and inputs present.
- Generate a preview/stills first; inspect scene composition, captions, and NOCT consistency.
- Export one MP4 at the established quality target.
- Run technical QC and independent visual/audio inspection on that exact file.
- Prepare the YouTube Shorts package and any platform-native variants separately.
- Present the final asset and evidence to the owner.
- Publish only after explicit approval.
- Capture analytics snapshots at consistent post-publication ages; use those results to choose the next experiment.

If the renderer environment or required assets are unavailable, the correct launch status is **DELAYED / BLOCKED**, not a lower-quality export or an unverified upload.

## 5. Safe next actions

1. Reconcile FM-001 script v3 vs registry v4 and editorial score 82.
2. Complete factual claim ledger and editorial revision for FM-001.
3. Resolve missing fonts, Natural Earth GeoJSON, FFmpeg/FFprobe, PocketSphinx and Kokoro model checks in a known free execution environment.
4. Produce a stills preview, then a single complete MP4; do not batch render.
5. Inspect and update registry only with exact artifact path, SHA-256, QC result, editorial score and owner approval state.
6. Keep FM-002 in development until its visuals and score meet the release gate.
7. Reconcile PR #6 / PR #26 / PR #31 with the live default branch before integration; do not merge as part of this audit.

## 6. Automated preflight result (2026-12-27)

**GitHub Actions:** run `52131502866`, commit `c0941f5dbee6b304140a44262a0c82e4aa630e49`; job `launch-preflight-contract` **SUCCESS**, 7/7 unit tests PASS.

The repository preflight correctly returned **BLOCKED** (this is the expected operational result, not a CI failure):

- FM-001: script exists; export missing; editorial score 82/85; owner approval pending.
- FM-002: script exists; export missing; technical QC not passed; editorial score 77/85; owner approval pending.
- Runner: FFmpeg, FFprobe, Python packages (NumPy, Pillow, ONNX, ONNX Runtime, Kokoro ONNX, PocketSphinx), both required fonts, Natural Earth GeoJSON, Kokoro model and voice pack were absent on the clean GitHub runner.
- Renderer source itself was present.

This confirms the gate is fail-closed and the current repository snapshot is not launch-ready. The clean runner is not claimed to be the owner's production environment; it demonstrates that the repository does not provision its full runtime inputs by itself.

## 7. Factual source references for FM-001

- Gaume & Puzrin, *Mechanisms of slab avalanche release and impact in the Dyatlov Pass incident in 1959*, Communications Earth & Environment (2021): https://www.nature.com/articles/s43247-020-00081-8
- ETH Zurich research summary: https://geomechanics.ethz.ch/project-list/Dyatlov_pass.html
- ETH Zurich / EPFL explanation of the proposed delayed slab-avalanche mechanism and remaining uncertainty: https://baug.ethz.ch/en/news-and-events/news/2021/01/a-new-take-on-an-old-mystery.html

Editorial wording must preserve that the avalanche is a scientifically modelled plausible explanation, not a proven final account. The researchers themselves describe the case as still open / not definitively solved.

## 8. Evidence boundary

This audit is based on the GitHub `master` tree and the specifically named open PR branches, plus Library file metadata and sampled frames from the three non-owner MP4 candidates. It does not prove access to the owner's YouTube Studio analytics, current account quota, a live renderer environment, or a finished FM-001 export. No publication or account-side change was performed.


## 9. Historical channel publication reconciliation (2026-12-27)

The connected channel lookup identifies DARK TRACE as `@noct.casefiles` (`UCuuKJqdfF6CcQHqquf01SqA`) and reports six public videos, four subscribers and 2,864 lifetime views at retrieval time. The owner has explicitly clarified that approvals for already-published videos were granted but the records were omitted from GitHub. Historical uploads therefore use the status `OWNER_ATTESTED_APPROVAL_OMITTED_FROM_RECORD`; this retrospective attestation does not approve any new candidate or edited version.

One known owner-supplied public upload, `He Left Without His Coat` (`pflysZlGzEc`), is recorded in `fox-media-pipeline/publication_ledger.csv`. The other five public upload IDs have not yet been enumerated because the connected upload-list operation requires five vidIQ credits and the available balance is zero. The inventory is intentionally marked PARTIAL; no IDs or script mappings are fabricated. See `docs/FOX_MEDIA_PUBLICATION_RECONCILIATION_2026-12-27.md` and `fox-media-pipeline/channel_identity.json`.

Historical publication ledger and production-candidate registry are separate sources of truth. Candidate rows FM-001 v4 and FM-003 remain unpublished and require approval for their exact final MP4 files.

## 10. Current launch workflow status

The render workflow was triggered by push as run `52138877062` (run 8) at 2026-12-27 16:37:49 UTC. At the last check it was `pending` and had no jobs returned. No successful render or MP4 artifact is claimed. The previous launch-preflight contract run `52131502866` passed 7/7 tests; this is a separate test result and does not prove a successful video render.
