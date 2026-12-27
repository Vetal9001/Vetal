# FOX MEDIA File Disposition & Migration Inventory v1
**Status:** working inventory; confirm exact paths and current branch heads before any migration  
**Date:** 2026-12-27

This is a decision register, not an instruction to delete or merge files. `RETIRE` means stop extending after replacement/parity proof; preserve history.

## Decision vocabulary
- **KEEP** — canonical source of truth or necessary active component.
- **REUSE** — retain capability but call it through a defined adapter/contract.
- **MERGE** — combine overlapping documentation or implementations after diff review.
- **REWRITE** — replace because current behavior/contract is insufficient.
- **RETIRE** — stop new development; preserve history and migration references.
- **VERIFY** — evidence is insufficient to decide.

## 1. Production components

| Existing material | Current role / evidence | Proposed decision | Required next action |
|---|---|---|---|
| `fox-media-pipeline/pipeline/ink.py` | Procedural visual primitives and styling | REUSE | Pin dependencies/config; define stable API and visual regression tests |
| `fox-media-pipeline/pipeline/fox_ink_render.py` | Scene-based INK renderer; used by recent candidate workflows | KEEP (2D engine) | Wrap behind shot-manifest input/output contract |
| `fox-media-pipeline/pipeline/fox_render.py` | Overlapping older/simple render path | RETIRE after parity check | Compare features and outputs; document any unique capability before freezing |
| `fox-media-pipeline/pipeline/fox_voice.py` | Kokoro/TTS, pronunciation and timing/alignment | REUSE | Freeze model/voice config; expose audio manifest and alignment output |
| `fox-media-pipeline/pipeline/fox_qc.py` | Automated technical media checks | KEEP, then REWRITE interface | Attach report to exact MP4 SHA-256; separate technical from creative/factual QC |
| `fox-media-pipeline/pipeline/setup.sh` | Runtime preparation | REWRITE incrementally | Pin versions, verify checksums, detect platform, fail closed; no paid downloads |
| `fox-media-pipeline/blender/render_shot.py` (PR #10 branch) | Blender launcher/package/preview wrapper | REUSE as experimental adapter | Prove actual Blender render, not package-only success |
| `fox-media-pipeline/blender/blender_scene.py` (PR #10 branch) | Archive environment scene; no approved NOCT asset | REUSE for environment prototype | Keep environment assets separate from character asset |
| `archive_evidence_shot.json` | Blender shot settings | REUSE as fixture | Validate against shared shot schema |
| `fm001_scenes.py`, `fm001_v4_scenes.py`, `fm003_scenes.py`, `fm007_scenes.py` | Story-specific 2D shot construction | REUSE | Keep versioned by content/editorial ID; move behind shot adapter later |
| `tools/test_fox_voice_alignment.py` | Voice timing tests | KEEP | Add regression fixtures for timing drift |
| `tools/fox_media_launch_preflight.py` | Launch/readiness checks | REWRITE | Resolve explicit candidate path/version; never silently test legacy script |
| `tools/viral_dna/collect_candidates.py` | Normalizes supplied candidate records | REUSE | Add real source adapters only after source policy and evidence model |
| `tools/viral_dna/score_candidates.py` | Scores supplied candidate records | REUSE | Treat score as prioritization, not proof of virality |
| `fox-media-pipeline/compute_mesh/` | Compute discovery/failover concept and tests | VERIFY / REUSE later | Do not connect production render until provider terms, quotas and resume semantics are verified |

## 2. Editorial and registry materials

| Material | Proposed decision | Reason / action |
|---|---|---|
| `scripts/FM-001.json` | KEEP as historical version | Do not overwrite with v4 |
| `scripts/candidates/FM-001_v4_candidate.json` | KEEP as explicit candidate | Make preflight consume this exact path and version |
| `scripts/FM-002.json` | KEEP | Research/editorial state must be reconciled before render |
| `scripts/FM-003.json` | KEEP | Preserve independent content ID and shot version |
| `scripts/FM-007A.json`, `FM-007B.json` | KEEP as A/B editorial variants | Distinguish hook/script variant from visual experiment |
| `scripts/_drafts-ru/` | KEEP as archive | Drafts are not release inputs unless promoted explicitly |
| `registry.csv` | REWRITE schema, preserve history | Separate editorial status, render status, QC status and release status |
| `publication_ledger.csv` | KEEP / VERIFY | Publication evidence must point to exact release ID and URL/metrics |
| `scripts/*_scenes.py` | REUSE | Link every scene to script version and shot ID |

## 3. Governance and documentation

| Material / branch | Proposed decision | Action |
|---|---|---|
| `CLAUDE.md` | KEEP, simplify | Entry point only; link to canonical context/policies |
| `FOX_MEDIA_CONTEXT_PACK.md` (PR #26) | KEEP as source-of-truth index | Must contain current branch/PR map and decision links |
| `FOX_MEDIA_PROJECT_CONTEXT.md` (PR #6) | MERGE selectively | Preserve canonical strategy/brand/NOCT facts; remove stale variants |
| `docs/NOCT_CHARACTER_BIBLE.md` (PR #6 branch) | KEEP as canonical NOCT spec after owner review | Do not duplicate canon in prompts/scripts |
| `FOX_RESOURCE_CONTROL.md` (PR #31) | KEEP as governance source after review | Enforce zero-cost and owner approval boundaries |
| `docs/FOX_MEDIA_QUALITY_RESET_2026-12-27.md` (PR #32) | KEEP | Defines prototype vs release-quality distinction |
| `docs/FOX_MEDIA_TOMORROW_TEST_PLAN_2026-12-28.md` (PR #32) | KEEP as historical test plan | Update only after reconciling actual runs/artifacts |
| `docs/FOX_MEDIA_VIRAL_DNA_*.md` (PR #34) | KEEP, consolidate by version | Separate methodology, data contract, and scan evidence |
| `docs/FOX_COMPUTE_MESH_BLUEPRINT.md` | KEEP as architecture proposal | Not evidence of live compute capacity |
| NOCT Desk / Approval Gateway / distribution docs | KEEP as separate subsystems | Do not collapse queue, approval, and publication into one component |
| FM-AUDIT-EXPORT / FOX DELTA docs | KEEP separately | Audit tooling is not part of video rendering |

## 4. Branch / PR integration policy
Known relevant workstreams from the audit:
- PR #32: launch candidates, preflight, INK workflow and quality reset.
- PR #34: VIRAL DNA.
- PR #31: resource control.
- PR #26: context synchronization.
- PR #10: Blender bootstrap.
- PR #6: Skills/design context.
- PR #3 and related compute branches: compute mesh architecture.
- PR #33: superseded launch-preflight branch; do not integrate alongside #32 without checking its unique commits.

Before any merge:
1. Refresh PR metadata and changed-file lists.
2. Compare branch base/head commits.
3. Identify unique commits and overlapping paths.
4. Build a dependency graph and conflict report.
5. Run tests on a clean integration branch.
6. Obtain owner approval for merge.

## 5. Known discrepancies to resolve
- Launch preflight in the #32 workstream must validate `scripts/candidates/FM-001_v4_candidate.json`, not only the legacy `scripts/FM-001.json`.
- Font discovery must use the runtime's actual environment/config resolution, not brittle static parsing of a Python assignment.
- Registry render status must be reconciled with successful workflow artifacts, but never upgraded to release-ready solely from technical QC.
- FM-007A/B duration and candidate target duration must agree or be explicitly documented as an intentional editorial change.
- A/B tests must declare whether they compare script/hook, visuals, sound, or all three. Do not claim a visual A/B test if only the opening line changed.
- GitHub Actions artifact URLs are temporary review outputs; preserve the final approved master in an owner-controlled archival location before treating it as durable. Default retention is 90 days unless repository policy changes it.

## 6. Non-destructive migration sequence
1. Freeze inventory snapshot.
2. Validate every branch and PR head against live GitHub.
3. Build file-level dispositions and dependency graph.
4. Select canonical contracts.
5. Add contract tests before moving files.
6. Introduce adapters while old paths remain callable.
7. Compare outputs on fixed fixtures.
8. Switch orchestrator only after parity.
9. Mark superseded components RETIRE; do not delete them.
10. Owner reviews and approves any merge or removal.
