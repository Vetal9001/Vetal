# FOX MEDIA Production Contracts v1
**Status:** proposed interface contract; documentation-only  
**Date:** 2026-12-27

## 1. Core principle
A story is not a video file, a render is not a release, and a passing technical test is not creative approval. Each stage emits an immutable, versioned artifact and a machine-readable record.

## 2. Story package
Required logical objects:
- `content_id`: stable ID (e.g. FM-007).
- `editorial_version`: immutable version (e.g. FM-007A).
- `research_manifest`: source URLs/IDs, retrieval date, rights notes.
- `claim_ledger`: claim text, status (VERIFIED / DISPUTED / HYPOTHESIS / RECONSTRUCTION), evidence references, allowed wording.
- `script`: narration and on-screen text, language, estimated duration.
- `storyboard`: ordered shot IDs, dramatic purpose, narration span, visual action, transition, sound intent.
- `platform_variants`: separate title/description/subtitle/CTA per platform.

## 3. Shot manifest
Each shot must declare:
- shot ID and sequence index;
- engine: `ink` or `blender`;
- scene file and scene version;
- expected duration and frame rate;
- canvas/resolution and color profile;
- camera/action description;
- assets with license/source/hash;
- audio/narration span;
- expected output files;
- QC rules and critical defects.

Engine-specific fields live in a namespaced `engine_config`, never as unvalidated ad hoc keys.

## 4. Engine adapter contract
Input: validated shot manifest + read-only asset references + explicit runtime config.
Output: rendered frame sequence or encoded shot, plus engine report:
- engine/version;
- runtime and hardware class (if available);
- source commit;
- manifest/config SHA-256;
- asset hashes;
- output hashes;
- resolution/FPS/duration;
- warnings and errors;
- deterministic flag and known nondeterministic inputs.

INK and Blender adapters must not write directly to release state. They only emit shot outputs and reports.

## 5. Audio contract
Audio is versioned independently:
- voice model/version and voice mix;
- exact text hash;
- pronunciation dictionary version;
- sample rate, channels, loudness target;
- alignment file and confidence;
- generated audio SHA-256;
- sound design/music rights metadata.

Voice alignment is checked against the exact narration hash. If script text changes, alignment becomes stale and must be regenerated.

## 6. Compositor contract
The compositor receives an ordered edit decision list:
- shot IDs and exact render IDs;
- in/out frames;
- transition type and duration;
- audio tracks and offsets;
- subtitle track and timing;
- target profile.

It emits one platform master and a composition report. No implicit "latest render" lookup.

## 7. QC report
Every QC report must include:
- exact target file SHA-256;
- tool/version and test-suite version;
- checks and measured values;
- PASS / FAIL / WARN / NOT_RUN per check;
- human review identity/role and timestamp where applicable;
- defect severity and required action.

Technical QC, factual QC, editorial QC, character QC, and release authorization are separate records.

## 8. Release package
A release package contains:
- final MP4;
- final MP4 SHA-256;
- subtitles/captions;
- title, description, hashtags/metadata;
- platform target and format profile;
- source commit and content/editorial versions;
- research/claim ledger references;
- audio, shot, render and compositor manifests;
- QC report references;
- rights/asset manifest;
- owner approval record bound to exact MP4 SHA-256.

The release package is immutable after approval. Any media or metadata change invalidates approval and requires a new release candidate.

## 9. State transition guards
- Research cannot become verified without source evidence.
- Script cannot be editorial-approved while critical claims are unresolved.
- Render cannot start without locked storyboard and available assets.
- Technical QC cannot imply editorial/factual approval.
- Release candidate cannot publish without owner approval bound to the exact hash.
- A changed script invalidates downstream audio alignment and renders as applicable.
- A changed shot invalidates its render and downstream composite.
- A changed final MP4 invalidates all QC and owner approval tied to the previous hash.

## 10. Version compatibility
Every schema carries `schema_version`. Readers must reject unsupported major versions. Unknown required fields fail closed. Optional extensions are namespaced. Migration scripts must preserve old manifests and record the source schema version.
