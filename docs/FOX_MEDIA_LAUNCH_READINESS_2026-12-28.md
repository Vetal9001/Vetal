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

Use `fox_ink_render.py` as the candidate canonical renderer for the illustrated pipeline. It uses Kokoro timing and attempts forced alignment against the final mixed audio. This remains a candidate renderer decision until a reproducible export and comparison are completed.

`fox_render.py` is a separate implementation and estimates word timings from text weights. It is not equivalent to the INK renderer. Avoid switching between them silently.

### Master baseline findings

The following findings describe the audited `master` baseline, not the updated launch branch:

- The master `setup.sh` did not install FFmpeg/FFprobe, PocketSphinx, fonts or Natural Earth GeoJSON.
- `ink.py` reads `FOX_MEDIA_FONTS` when supplied and otherwise falls back to the legacy `/mnt/project-files/fox-media/brand/fonts/` path; the master tree did not contain the fonts.
- FM-001 scene 2 reads `/tmp/geo/land50.geojson`; the master setup did not provision it.
- The master setup did not provide a complete preflight for runtime binaries, font readability, map data, and model integrity.

### Launch-branch remediation and current result

The launch branch adds a setup script that installs FFmpeg/FFprobe, eSpeak NG, Python renderer dependencies including PocketSphinx, Kokoro model/voices, Google Fonts (Special Elite and Oswald), and Natural Earth land GeoJSON. The render workflow explicitly sets `FOX_MEDIA_FONTS` and runs from the pipeline directory.

The first actual render attempt (run `52138877062`) confirmed that dependency installation and the non-empty-file checks completed, but then failed for two concrete reasons:
1. The forced-alignment test file called the nonexistent name `group_segments` instead of the implemented `_segments_to_word_times`; those test references are now corrected.
2. Pillow could not open `Oswald.ttf` during FM-003 scene import. The setup script now downloads a pinned static Oswald Bold TTF (all current scene calls request Bold), passes the resolved font directory explicitly into its validation step, and loads both font files through Pillow before rendering. This validation has not yet been confirmed by a successful render.

The next render run is `52139238397` (run 12), pending at the last check. Do not claim a render or export until its final status and artifacts are inspected.

No font substitution, frame-rate reduction, or renderer switch is authorized.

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

**GitHub Actions:** historical run `52131502866` passed 7/7 tests on the earlier preflight implementation. Updated launch-branch run `52139097149` also completed **SUCCESS** for the preflight contract tests. Latest registry-alignment run `52139620460` completed **SUCCESS**, with 8/8 tests passing.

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

One owner-supplied video URL, `He Left Without His Coat` (`pflysZlGzEc`), is recorded as an unverified lead in `fox-media-pipeline/publication_ledger.csv`; its membership in this connected channel is not independently cross-verified. All six public upload IDs remain to be enumerated because the connected upload-list operation requires five vidIQ credits and the available balance is zero. The inventory is intentionally marked PARTIAL; no IDs or script mappings are fabricated. See `docs/FOX_MEDIA_PUBLICATION_RECONCILIATION_2026-12-27.md` and `fox-media-pipeline/channel_identity.json`.

Historical publication ledger and production-candidate registry are separate sources of truth. Candidate rows FM-001 v4 and FM-003 remain unpublished and require approval for their exact final MP4 files.

## 10. Current launch workflow status

The render workflow run `52138877062` (run 8) completed **FAILURE**: three alignment tests errored because of an incorrect test function name, and FM-003 scene import failed because Pillow could not open Oswald.ttf; no MP4 artifact was created. The alignment test references were corrected. The font asset was replaced with a pinned static Oswald Bold file (the scenes request Bold only), and setup now validates both fonts with Pillow while explicitly passing the font directory. Retry run `52139238397` (run 12) was cancelled before a job started when a newer commit superseded its pending concurrency slot. Latest retry run `52139482786` (run 15) is pending with no job assigned at the last check. No successful render or MP4 artifact is claimed.
