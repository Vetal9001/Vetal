# FOX MEDIA — Baseline Audit

**Audit date:** 2026-12-20  
**Repository:** Vetal9001/Vetal  
**Audit branch:** fox-media/consolidated-update-spec-2026-12-20  
**Scope:** all visible branches, all eight open pull requests, current default branch, GitHub Actions evidence, render pipeline, NOCT Desk, Claude Skills, distribution gate, image MCP branch, and current DARK TRACE content package.  
**Method:** read-only GitHub inspection and static review; selected upstream Cloudflare documentation checked. No merge, deploy, publish, credential change, paid resource, or production request was performed.

## Executive verdict

**FOX MEDIA is not launch-ready for public video publication.** The repository contains useful scripts, documentation, tests, and draft content, but there is no independently verified current MP4 export that passes the approved production gates. The active project documentation and most newer subsystems remain in unmerged branches.

The immediate objective for the 2026-12-21 sprint must be one reproducible, technically verified, editorially accepted production export—not additional architecture.

### Current state by evidence

| Area | Evidence-based status | What is actually established |
|---|---|---|
| Default branch | BACKUP / INCOMPLETE | master contains 15 tracked pipeline files; no current project context, Skills, NOCT character documentation, distribution package, or image MCP |
| Render pipeline | PARTIAL / UNKNOWN E2E | Two renderers and scripts exist; active entry point is ambiguous; no current export was available for independent inspection |
| FM-001 | REVISION / QC UNKNOWN | Registry records editorial 82/100 and owner approval pending; referenced MP4 is not tracked at its stated path |
| FM-002 | REVISION | Editorial 77/100; visuals pending; no owner approval or publication |
| Mary Celeste DT-001 | DRAFT | Research dossier, platform-native scripts, and shot list exist in PR #8; no rendered media or asset provenance records |
| NOCT character system | DOCUMENTED / NOT PRODUCED | Character bible and production rules exist in PR #6; no approved production-ready turnaround/animation asset in the repository |
| NOCT Desk | TESTED_IN_EMULATION | 108/108 Node tests recorded on PR #2 branch; real D1 and Telegram integration are not verified |
| Image MCP | BRANCH ONLY / NOT DEPLOY-READY | 103/103 local stub tests recorded; real model, account, iPhone connector and deployment are unverified |
| Claude Skills | PACKAGE BUILT / NOT INSTALLED | PR #6 CI produced a ZIP artifact; no evidence of manual import or successful trigger in Claude iPhone |
| Distribution | METADATA-ONLY | PR #8 validates release metadata; it does not upload, schedule, or publish |
| Monetization | NOT READY | No public content performance or verified platform eligibility evidence |
| FOX WATCHDOG / TREND RADAR / PRODUCTION LINE | PLANNED | Specifications and Skills exist; no verified autonomous production services or scheduler |
| FOX PERFORMANCE LAB | CORRECTLY DEFERRED | No usable published-channel analytics yet |
| FOX MEMORY | EXCLUDED | Remains deferred by owner decision |

## 1. Repository and branch map

The default branch is master at bfd2190a8c38929659dddf5ce7ee9c995f55f80f. GitHub reports the master branch as unprotected. The branch-protection endpoint was not readable by this integration, so no additional rules are assumed.

All 8 pull requests are open and unmerged. No standalone GitHub Issues were returned by the open-issues query; the visible open work is represented by PRs.

| Branch | Current purpose / finding |
|---|---|
| master | Backup render pipeline only |
| claude/project-thread-6iyoas | PR #1, FM-AUDIT-EXPORT |
| claude/project-thread-lom67q | PR #2, NOCT Desk v0.1.5 implementation branch |
| claude/project-thread-ttifrv | PR #2 base; older NOCT Desk v0.1.1 line |
| claude/project-thread-t520r4 | Unassociated branch containing an older pipeline + NOCT Desk snapshot; no PR |
| fox-image-mcp | Unassociated image-generation MCP branch; no PR |
| fox-media/consolidated-update-spec-2026-12-20 | PR #3, backlog and FOX Technical Manager specification |
| fox-media/qc-hardening-2026-12-20 | PR #4, media QC hardening |
| fox-media/one-day-launch-sprint-2026-12-21 | PR #5, sprint specification |
| fox-media/skills-design-context-2026-12-20 | PR #6, Skills, design system, project context, NOCT documentation and decision inventory |
| fox-media/skill-deployer-2026-12-20 | PR #7, Skill packaging/deployer; targets PR #6 branch |
| fox-media/minimal-monetization-architecture-2026-12-20 | PR #8, distribution architecture, release gate and Mary Celeste content |

### Pull request state

| PR | State | Base | Audit note |
|---|---|---|---|
| #1 FM-AUDIT-EXPORT | Open, not draft | master | No CI workflow or review submission found |
| #2 NOCT Desk | Open, draft | claude/project-thread-ttifrv | Not based on master; no CI workflow; 108 tests are emulation |
| #3 consolidated update queue | Open, draft | master | Documentation only |
| #4 QC hardening | Open | master | CI passed; unit tests only, no real MP4 integration test |
| #5 one-day sprint | Open, draft | master | Documentation only |
| #6 Skills/design/context | Open | master | CI passed; artifact built, not installed into Claude |
| #7 Skill deployer | Open, draft | PR #6 branch | CI passed on an older PR #6 base commit; overlapping packaging workflow |
| #8 distribution/release gate | Open, draft | master | CI passed; metadata validator only, no publishing |

PR links:
- https://github.com/Vetal9001/Vetal/pull/1
- https://github.com/Vetal9001/Vetal/pull/2
- https://github.com/Vetal9001/Vetal/pull/3
- https://github.com/Vetal9001/Vetal/pull/4
- https://github.com/Vetal9001/Vetal/pull/5
- https://github.com/Vetal9001/Vetal/pull/6
- https://github.com/Vetal9001/Vetal/pull/7
- https://github.com/Vetal9001/Vetal/pull/8

PR #2's title says v0.1.4, while package.json, README and changelog in its head branch say v0.1.5. This is a PR-title metadata mismatch, not evidence that the branch code is v0.1.4. PR #2 targets claude/project-thread-ttifrv rather than master; merging it would not itself integrate NOCT Desk into master.

PR #7 targets PR #6 but its recorded base SHA cb79ed83c18c4bfaa05d2df26aa5a4e39ddc314d is older than the current PR #6 head 9b5812dd27bfe9f6104003d0e6f3a458cb1c7e96. Re-run validation against the current combined tree before considering it.

## 2. CI and test evidence

Latest observed successful workflows:
- PR #4 QC tests: run 50670325556 — success.
- PR #6 Skills validation: run 50689085617 — success; produced fox-media-skills artifact.
- PR #7 Skill Deployer: run 50676786500 — success; produced fox-media-skills-release artifact.
- PR #7 Skills validation: run 50676786489 — success.
- PR #8 distribution gate: run 50678922432 — success.

Interpretation:
- PR #4's passing workflow proves the unit tests pass; it does not prove a rendered video passes QC.
- PR #6 proves Skill frontmatter validation and ZIP packaging; it does not prove Claude mobile imported or invoked the Skills.
- PR #7 proves the packager/deployer tests and release-bundle creation; it does not install Skills into the user's account.
- PR #8 proves the metadata validator's test cases; it does not prove source files, rights, factual claims, owner identity, or a platform publication.
- PR #1 and PR #2 have no GitHub Actions validation workflow in their respective branches.
- PR #3 and PR #5 are documentation proposals, not executable implementations.

PR #6 and PR #7 both build and upload Skill packages with 30-day retention. The repository currently has many duplicate artifacts from repeated pushes. Consolidate to one release workflow and avoid generating a new release artifact for every documentation push.

## 3. P0/P1 production blockers

### P0 — no current independently verifiable production MP4

master's registry.csv lists FM-001 as 1080x1920, 60 FPS, 15.49 Mbps, AAC 48 kHz, -15.6 LUFS and technical QC PASS, pointing to:

fox-media/videos/FM-001-v4-test03/FM-001.mp4

That MP4 is not present in the tracked master tree or the inspected PR trees. The registry row also says the editorial score is not self-scored, ChatGPT audit is pending at REVISION 82, owner approval is pending, and publication is no/no. Therefore the historical QC claim cannot be independently rechecked from the current repository. For this audit, the export status is UNKNOWN until the actual file and its QC report are supplied.

FM-001's current script file is v3, while the registry path names v4-test03. Reconcile the exact script-to-export version before using the registry row as evidence.

FM-002 is script v2 with REVISION 77 and visuals pending. It is not release-ready.

### P0 — renderer entry point and dependency mismatch

master contains both fox_render.py and fox_ink_render.py. They are not equivalent:
- fox_ink_render.py uses the INK NOIR scene renderer and voice timing/forced alignment path.
- fox_render.py estimates word timing from text length and scene duration.
- README directs the user to fox_ink_render.py, while master setup.sh comments direct execution of fox_render.py.
- fox_voice.py imports PocketSphinx inside the forced-alignment path, but master setup.sh installs kokoro-onnx, soundfile, pillow, numpy, pycairo and onnx—not PocketSphinx.

PR #6 proposes the missing dependency/documentation correction, but it is not merged. Select one canonical renderer, align setup and README, pin dependencies, and verify a clean environment from scratch.

The model download in master setup.sh has no checksum verification, and pip dependencies are not pinned. Add reproducibility/integrity checks before treating setup as production-safe.

### P1 — QC does not yet prove the user's no-stutter requirement

PR #4 adds useful fail-closed checks for dimensions, H.264, frame cadence, bitrate, AAC 48 kHz, A/V duration, freezes, loudness and peak. However:
- the 60 FPS gate uses mpdecimate's retained-frame ratio as a proxy for unique frames; legitimate static holds or deliberately held illustration frames may be flagged;
- freezedetect is configured for freezes over 1 second, so sub-second stalls can pass;
- unit tests validate helper logic and synthetic metrics, not a real rendered export;
- no actual video fixture exercises the complete ffprobe/ffmpeg path.

Add short-stutter detection and real synthetic MP4 fixtures. Then run the complete QC on the actual production export. Do not weaken the 60 FPS owner target or convert missing media into PASS.

### P1 — no proven iPhone-to-render workflow

The pipeline is CLI-based. The repository does not establish a working cloud render environment, a verified invocation path from Claude on iPhone, or an end-to-end workflow that returns a real MP4. The image MCP branch is not deployed. Until this is solved, scripts and storyboards are not production output.

## 4. NOCT Desk — PR #2

The head branch package.json and README say v0.1.5. Its test/RESULTS.txt records 108/108 passing tests. The tests use node:sqlite emulation and fake Telegram responses.

The branch includes a proposed real-D1 harness, but:
- the harness is explicitly marked NOT DEPLOYED;
- its smoke tests run the harness logic against FakeD1 / node:sqlite, not Cloudflare D1;
- the harness's Telegram client is a stub;
- scenarios D6 (double Confirm through webhook) and D7 (old-version matrix) remain emulation-only;
- no real isolated D1 integration run or real Telegram API result is in the repository;
- the PR is draft and has no GitHub Actions workflow.

The repository README claims v0.1.1 was deployed to a private TEST channel and records one live test publication. This claim was not independently checked against the Cloudflare account in this audit. Treat v0.1.2–v0.1.5 as branch-only and not deployed.

Required next verification, only with separate owner approval: separate test Worker, separate test D1, no production D1 binding, fake/no Telegram send, concurrency, retries, UNKNOWN recovery, audit rollback, Worker interruption and duplicate-send invariants. Never run the harness against production resources.

## 5. FM-AUDIT-EXPORT — PR #1

The exporter has useful controls: text secret/PII scans, SHA-256 inventory, ZIP CRC/member verification, oversize handling, source unchanged checks, and default exclusion of unknown binary files. The PR reports 12/12 synthetic tests and a manual copy run of PASS_WITH_WARNINGS.

Limitations:
- no GitHub Actions workflow or independent review submission was found;
- the default configured source path character/FM-CHAR-006-noct is not present in the inspected PR #1 branch tree, so the default run is not reproducible from that branch as checked;
- JPEG/JPG/HEIC and several other image types are classified MEDIA_META_UNCHECKED and included with a warning; EXIF/GPS metadata is not inspected;
- video metadata scanning does not inspect the visual frames or audio content for personal information;
- a PASS_WITH_WARNINGS export is not a clean privacy/security PASS.

Use only a curated project copy. Do not include owner reference media or personal files in an audit archive without explicit approval. Do not describe the exporter as a complete privacy scanner.

## 6. Claude Skills and continuity — PRs #6 and #7

PR #6 contains four project Skills, CLAUDE.md, FOX_MEDIA_PROJECT_CONTEXT.md, FOX_MEDIA_DESIGN.md, NOCT character documentation, and the historical decision inventory. Its latest CI run built a ZIP artifact.

This is a good durable project handoff, but it is not installed in Claude mobile. The owner must manually import the ZIP through Claude's Skills interface and test each Skill. GitHub cannot silently install or activate Skills in the personal Claude account.

PR #7 adds a packaging/release manifest and checksums, but duplicates PR #6's ZIP workflow. Consolidate the workflows and revalidate on the latest PR #6 tree before any merge decision.

FOX PROOF OF PROGRESS and LIMIT SAVER are not evidenced as implemented services in the inspected repository. Progress reporting is described in documentation; no automated weekly before/after report or context-saving monitor is verified.

## 7. FOX image MCP — unassociated branch fox-image-mcp

This branch contains a substantial Cloudflare Workers AI image MCP implementation. It is not a PR, not in master, and has no GitHub Actions workflow. The recorded 103/103 tests use a fake AI model in local Wrangler/workerd tests; results.json explicitly says this does not prove real Cloudflare inference, Neuron cost, CPU limits, Claude iPhone connector, or Network secrets.

Positive findings:
- the model ID @cf/black-forest-labs/flux-2-klein-4b exists in Cloudflare Workers AI;
- current Cloudflare documentation lists a 10,000-Neuron daily no-charge allocation on Workers Free, with operations failing above that limit unless the account is on a paid plan;
- the branch's 7,000 production budget and 8,000 hard cap are below that free allocation;
- SQLite-backed Durable Objects are available on Workers Free;
- model multipart form-data usage and four-reference-image limit match Cloudflare's published integration guide.

Deployment blocker:
- wrangler.jsonc and wrangler.test.jsonc declare IMAGES_KV and OAUTH_KV bindings without namespace IDs. Current Wrangler documentation marks the KV namespace id as required. The README's claim that Wrangler automatically provisions these bindings is not supported by the current Wrangler configuration documentation. Create separate namespaces and supply their IDs before attempting a deployment. No deployment was attempted.

Security/authority items to fix before live use:
1. get_image_link returns a signed link for any known image ID without requiring approved=true. This allows an unapproved draft to be shared externally (for example, to Canva).
2. approve_image is callable as an ordinary authenticated MCP tool. The Worker cannot distinguish a human owner confirmation from an autonomous agent tool call. Add a genuine owner confirmation mechanism or keep the tool unavailable to autonomous workflows.
3. archive_image describes a private GitHub archive but does not verify that GITHUB_REPO is private. If configured against a public repository, generated images can become public. Keep GITHUB_TOKEN/GITHUB_REPO unset until a privacy check is implemented and approved.
4. If GitHub fetch throws a network exception after claimArchive, the archive claim is not released; the image can remain stuck as claimed. Add a try/finally or recoverable state.
5. The branch commits fox-image-mcp/tools/__pycache__/fox_pull_images.cpython-313.pyc. Add __pycache__/ and *.py[cod] to .gitignore and remove the binary from source control.
6. No live Cloudflare model call, real quota measurement, OAuth connection from Claude iPhone, or approved-image export to the render container has been demonstrated.

Do not deploy this branch until the KV configuration and approval/privacy issues are corrected and reviewed. No paid plan, trial, credit purchase, or billing upgrade is permitted.

Cloudflare references checked:
- Workers AI pricing and free allocation: https://developers.cloudflare.com/workers-ai/platform/pricing/
- FLUX.2 klein 4B model: https://developers.cloudflare.com/workers-ai/models/flux-2-klein-4b/
- Model multipart/reference-image guide: https://developers.cloudflare.com/changelog/post/2026-01-15-flux-2-klein-4b-workers-ai/
- Workers Free Durable Objects: https://developers.cloudflare.com/workers/platform/pricing/
- Wrangler KV namespace binding requirements: https://developers.cloudflare.com/kv/concepts/kv-namespaces/

## 8. Distribution gate — PR #8

The gate is metadata-only and correctly states that it does not upload or publish. It checks declared platform, title/caption/source dossier fields, QC/rights/factual status fields, and a digest bound to the manifest's release contents and platform list.

It does not:
- verify that the referenced file actually exists or matches a checksum; file_exists is only a Boolean supplied by the manifest;
- independently establish factual, rights or QC PASS; these are asserted fields;
- authenticate approved_by; any non-empty string can be supplied, so the approval record is not proof of the owner's identity or action;
- publish, schedule, or upload anything.

Before another system relies on this as an owner approval gate, verify actual file bytes and hashes, and use an authenticated owner-approval mechanism bound to the exact digest and exact platform set. Until then it is a useful metadata validator, not a secure publication authorization service.

## 9. DARK TRACE content and factual review

### FM-001 — Dyatlov Pass
- Script in master is v3.
- Registry records editorial REVISION 82, below the approved 85 threshold.
- Registry points to a v4-test03 MP4 not present in the tracked repository.
- Owner approval and publication are pending.
- Script voice field uses am_michael:0.6 + am_fenrir:0.4, while the documented baseline voice is am_fenrir. Treat the blend as unapproved until the owner accepts it.

### FM-002 — Somerton Man
- Script v2; registry says REVISION 77 and visuals pending.
- No owner approval or publication.
- Do not use the script as release-ready.

### DT-001 — Mary Celeste
PR #8 contains a research dossier, separate platform-native scripts for YouTube Shorts, TikTok, Instagram Reels and Telegram, plus a shot list. The scripts are meaningfully adapted rather than identical reposts. The release state is DRAFT and the asset ledger says no media export is attached.

Factual/source fixes before production:
- The dossier's HISTORY.com URL currently redirects to an unrelated HistoryTV Denmark homepage; replace it with an accessible historical source.
- The Historical Association article says the Dei Gratia found the ship on 4 December 1872 and that some sails remained set; Smithsonian reports 5 December and approximately 400 miles east of the Azores. A specialist reference based on Charles Fay's 1942 work and citing the 1872 Vice-Admiralty testimony explains the discrepancy: the vessel was found on 4 December civil time, while the Dei Gratia log entry was dated 5 December sea-time. Phrase the date carefully and document the convention.
- Change “The sails were still up” to “Some sails were still set”; the specialist reference identifies the lower topsail, jib and fore-topmast staysail as set, with other sails furled or missing. Cite the source.
- Preserve the distinction between verified facts and the pump/weather/chronometer hypothesis. Do not turn the proposed evacuation scenario into a confirmed reconstruction.
- Complete final editorial review, pronunciation check, asset provenance and actual-media QC before owner approval.

Sources checked:
- Smithsonian Magazine: https://www.smithsonianmag.com/history/abandoned-ship-the-mary-celeste-174488104/
- Historical Association: https://www.history.org.uk/publications/categories/301/resource/10590/the-mary-celeste-the-history-of-a-mystery
- Specialist reference summarizing Charles Fay (1942) and citing 1872 testimony/correspondence: https://www.maryceleste.net/facts.htm

## 10. NOCT character and production assets

PR #6 documents NOCT's identity, INK NOIR — RED ACCENT art direction, T1 VELVET base / T2 PLUSH close-up texture, acting grammar, and the owner's recurring dexterity object.

The actual object-handling vocabulary remains intentionally incomplete until the owner supplies the demonstration video. Do not invent specific tricks, grip transitions or rhythm.

A targeted Library search for the registry's FM-001 export did not surface an MP4; it returned image assets instead. The referenced export therefore remains unlocated outside GitHub as well.

The Library contains candidate NOCT artwork, including a composite character-sheet image and a separate dexterity-object scene. These files are not in GitHub and have not been confirmed as canonical production references. The character sheet introduces candidate details such as a red scarf, left-ear notch, red vertical pupils and “PHANTOM · Variant 05”; do not promote these details to canon without owner approval. The object scene is an illustration, not a photograph of the physical item: it does not clearly establish the fishing-line construction or demonstrate handling technique. Keep the owner-confirmed character bible and physical reference as the source of truth.

No approved production-ready turnaround, animation rig, scene asset library, or rendered NOCT sequence is evidenced in the inspected branches. The character system is documented and has candidate artwork, but is not yet production-proven.

## 11. Governance and security

- master is reported unprotected; enable required checks/review only after owner approval of repository settings.
- No PR is merged. Do not merge any PR as part of this audit.
- No real Cloudflare account verification was available in this read-only GitHub audit.
- Do not expose secrets, private channel identifiers, personal reference media, or credentials in GitHub.
- Keep the 0 EUR limit. No paid plan, subscription, API, model credit, GPU, trial or auto-renewal.
- Keep publishing, production deployment, merging, credential changes, private-media uploads, destructive operations and material character/voice changes owner-gated.
- Keep FOX MEMORY excluded.
- Keep FOX PERFORMANCE LAB deferred until real publications and usable analytics exist.
- Treat missing evidence as UNKNOWN, never PASS.

## 12. Deadline plan — 21 December 2026

The sprint document sets the start at **11:00 Europe/Prague** and requires a verified launch-ready state or first production batch within one working day. For planning, use 19:00 Europe/Prague on 21 December as the proposed end of an eight-hour work window unless the owner specifies otherwise.

### Before 11:00
1. Freeze scope: no new architecture modules.
2. Select the canonical renderer and reconcile its setup instructions/dependencies.
3. Identify the exact source script/version for the first export.
4. Confirm a free, reproducible render environment can actually be invoked from the available workflow.
5. Keep all content DRAFT; no publishing.

### 11:00–13:00 — P0 technical proof
1. Start the selected renderer in a clean environment.
2. Fix only blocking setup/dependency issues.
3. Produce one actual MP4.
4. Preserve the actual file and exact script/renderer/model versions.
5. Run the full QC on that MP4 and inspect it visually and audibly.

If no free render environment is available, stop pretending the pipeline is ready. Record the precise blocker and pivot to completing the first production package without claiming an export PASS.

### 13:00–16:00 — P0 editorial proof
1. Choose one story, not several simultaneous pilots.
2. Complete factual ledger and final English script.
3. Verify pronunciation, timing, hook, pacing and ending.
4. Integrate NOCT as an active participant in the scene.
5. Score editorial quality; minimum 85/100.

### 16:00–19:00 — P1 release preparation
1. Create platform-native versions and Telegram discussion material.
2. Record asset provenance and rights status.
3. Re-run technical and editorial gates on the exact final assets.
4. Produce a concise before/after evidence report.
5. Leave every destination in DRAFT until separate owner approval.

### Sprint acceptance
Either:
- A — launch-ready: reproducible pipeline, one real export passes technical QC, editorial score >=85, factual/legal/rights checks pass, and a first platform-native batch is prepared; or
- B — production underway: a complete, verified story package and platform-native drafts exist, with the exact render blocker documented.

Do not report success based only on code, documentation, a storyboard, a ZIP artifact, a unit-test pass, or a manifest.

## 13. Ordered remediation backlog

**P0 — before production claims**
1. Resolve renderer entry point and PocketSphinx setup; verify a clean install.
2. Produce and inspect a real MP4; reconcile registry path/version and replace unverified QC PASS with UNKNOWN until evidence exists.
3. Fix QC's sub-second stutter coverage and test the complete tool against real media.
4. Raise the selected story to >=85/100 and complete fact/pronunciation/rights checks.

**P1 — before enabling integrations**
5. Fix PR #8 file/hash verification and authenticated owner approval.
6. Fix fox-image-mcp KV namespace IDs, unapproved-link access, human approval gate, private-repository check, and archive retry recovery.
7. Run isolated real D1 tests for NOCT Desk only after separate owner approval.
8. Complete independent privacy/security review of FM-AUDIT-EXPORT; make the default source path reproducible.

**P2 — repository hygiene and efficiency**
9. Rebase PR #7 on the latest PR #6 head and consolidate duplicate artifact workflows.
10. Remove committed Python bytecode and update .gitignore.
11. Pin Python dependencies and verify downloaded model checksums.
12. Add branch protection only with owner approval.

**P3 — after first verified production batch**
13. Implement FOX WATCHDOG.
14. Implement FOX TREND RADAR.
15. Implement FOX PRODUCTION LINE.
16. Defer FOX PERFORMANCE LAB until channel analytics exist.
17. Keep FOX MEMORY excluded.

## Final audit conclusion

The project has made meaningful progress in documentation, tests, content research and workflow design. However, the production bottleneck is still the absence of a current, reproducible, independently verified MP4 and a proven iPhone-accessible render workflow.

The next sprint should be judged by one real output and its evidence. Do not merge or deploy any proposal merely to make the repository look complete.


---

## 11. Refreshed audit addendum — 2026-12-20 (after latest branch updates)

This addendum supersedes earlier snapshot values where branch heads or PR counts changed. It is a read-only static review of repository state and GitHub Actions evidence. It does not claim a live Cloudflare/Telegram verification or a real media export.

### Updated repository / PR snapshot

There are now **9 open, unmerged PRs** (#1–#9). The default branch remains `master` at `bfd2190a8c38929659dddf5ce7ee9c995f55f80f`. No PR was merged and no deployment/publication was performed by this audit.

| PR | Current state | Latest relevant evidence / blocker |
|---|---|---|
| #1 FM-AUDIT-EXPORT | Open, not draft; based on master | No check-runs / CI workflow on its head. Static review only. |
| #2 NOCT Desk | Open, draft; based on `claude/project-thread-ttifrv`, not master | Branch says v0.1.5; PR title says v0.1.4. No CI check-runs. README claims v0.1.1 was deployed to Workers Free and made one post to a private TEST channel on 2026-12-19; this claim was not independently verified against Cloudflare/Telegram. v0.1.2–v0.1.5 and the real-D1 harness are explicitly not deployed. |
| #3 consolidated update queue / this audit | Open, draft; based on master | Documentation only. |
| #4 QC hardening | Open, not draft; based on master | Two successful check runs exist on exact head `8fa2213006126489e702b4c80ffa1e3cd7e51fab`. They run unit tests and compile the module; no real MP4 integration test. |
| #5 one-day sprint | Open, draft; based on master | Documentation only. |
| #6 Skills / design / context | Open, not draft; based on master | Current head `a9fdf3dd5647c4a1f5779bc1a298dfd3e6c6c77e` has successful Skills validation check-runs. ZIP packaging and artifact upload are verified; Claude mobile import/activation is not. |
| #7 Skill Deployer | Open, draft; targets PR #6 branch at stale base `cb79ed83c18c4bfaa05d2df26aa5a4e39ddc314d` | Its own head CI passed. It is not validated against current PR #6 head `a9fdf3d`; rebase/retest required. It packages and verifies a ZIP; it does not install Skills into Claude. |
| #8 distribution / monetization | Open, draft; based on master | Two successful check-runs on exact head `d80dcac3abcff68923762710a7a931489e880f21`. Metadata validator only; important artifact-binding gap below. |
| #9 historical origin archive | Open, draft; targets PR #6 branch at base `9b5812dd27bfe9f6104003d0e6f3a458cb1c7e96` | One documentation commit; base is behind current PR #6 head `a9fdf3d`. Rebase/retarget and revalidate before merge. This remains a partial reconstruction, not a verbatim transcript archive. |

### Additional verified findings

#### P1 — release approval is not bound to the actual media bytes (PR #8)

`tools/distribution_gate.py` hashes the JSON manifest, not the referenced MP4 bytes. It accepts `file_exists: true` as a user-supplied Boolean and does not open the path, calculate an asset SHA-256, or compare the file to an approved hash. The approval digest therefore remains valid if a different file is substituted at the same path after approval. The field `approved_by` accepts any non-empty string and does not authenticate the owner.

**Required fix before relying on this as a release gate:** each asset must carry a SHA-256 of the actual exported file; the validator must safely resolve the path inside the release root, verify the file exists and recompute its hash; approval must be authenticated and bound to the exact asset hashes and exact platform set. Until then, this is a metadata consistency checker, not a secure owner-approval control.

#### P1 — QC's A/V check measures duration parity, not synchronization (PR #4)

The check labelled `A/V sync (<=50 ms length diff)` compares the audio and video stream durations. It does not compare stream start timestamps or packet/frame presentation timestamps. Equal durations do not prove that the audio is aligned with the picture. Rename this to duration parity or add a real timestamp-offset/synchronization check.

The freeze detector only flags freezes longer than one second; short visible stalls can pass. The `mpdecimate` retained-frame ratio is a heuristic, not a perceptual proof of smooth motion. The tests exercise parsers and synthetic metric dictionaries, not the complete FFmpeg pipeline against controlled MP4 fixtures. No current production MP4 was available, so the real export status remains UNKNOWN.

#### P1 — NOCT Desk is not production-verified at its current branch version (PR #2)

The branch README explicitly states that v0.1.1 is the only version deployed to a private test channel, with one live test publication; v0.1.2–v0.1.5 are branch-only. It also explicitly says the real-D1 harness is NOT DEPLOYED and that its smoke tests run against FakeD1/node:sqlite, not Cloudflare D1. The Telegram client in the harness is a stub. Scenarios D6 and D7 remain emulation-only. The README lists real D1 behaviour, real Telegram responses, Workers Free CPU time and concurrency as unverified.

The recorded 108/108 result (88 regression tests plus 20 emulated real-D1-harness smoke tests) is useful regression evidence, but it is not a real-provider integration result. Keep the current branch out of production until an isolated test Worker + separate test D1 validation is explicitly approved and completed. Never bind the harness to production D1 or send real channel messages during fault tests.

#### P1 — FM-AUDIT-EXPORT is a useful filter, not a complete privacy scanner (PR #1)

The current configuration treats files with unverified binary content as excluded by default, which is a good fail-closed default. However, formats classified as `MEDIA_META_UNCHECKED` (including common JPEG/JPG image files under the configured rules) are included with a warning. EXIF/GPS metadata is not inspected for those formats, and video/audio frames are not scanned for visible or audible personal information. The branch also has no CI check-run. Use a curated copy, do not export owner reference media without separate approval, and treat `PASS_WITH_WARNINGS` as a warning-bearing package rather than a clean privacy pass.

#### P1 — FOX image MCP remains an unassociated, non-deployable branch

The current `fox-image-mcp` tree still has no PR or CI workflow and includes a committed Python bytecode file under `tools/__pycache__/`. Its recorded 103/103 tests explicitly use a fake Workers AI model; they are not evidence of live inference or real free-quota behaviour.

Static review reconfirms:
- `wrangler.jsonc` declares `IMAGES_KV` and `OAUTH_KV` without namespace IDs while its comment claims Wrangler provisions them automatically; verify/fix this against the current Wrangler requirements before any deployment.
- `get_image_link` returns a signed link for any known image ID without requiring `approved=true`; a draft can therefore be shared externally before approval.
- `approve_image` is exposed as an ordinary authenticated MCP tool; the service cannot distinguish a human owner's deliberate approval from an autonomous agent calling the tool.
- `archiveImage` reserves an archive claim before the GitHub request and releases it on an HTTP error, but a thrown network exception is not caught and can leave the image stuck as claimed.
- The archive code calls the destination a private GitHub archive but does not itself verify that the configured repository is private.

Do not deploy or connect this MCP until the binding, approval, link-sharing, archive-recovery, repository-privacy and bytecode issues are fixed and reviewed. No live model call or paid-resource action was performed.

### Renderer / runtime readiness

The default branch and the image-MCP branch both retain two non-equivalent renderers. The setup script still installs unpinned Python dependencies and downloads the Kokoro model files without a checksum verification step. The earlier mismatch between the documented `fox_ink_render.py` path and setup comments pointing to `fox_render.py` remains a reproducibility concern. PocketSphinx is required by the forced-alignment path; verify the corrected Skills branch setup in a clean environment rather than assuming it is already present in master.

### Launch decision and sprint priority

**Public launch remains NO-GO.** No independently inspected production MP4, full end-to-end render/QC proof, completed Claude iPhone Skill import, or approved release package is present. Mary Celeste remains DRAFT. The repository's one-test Telegram publication claim is not a public launch.

For the 2026-12-21 11:00 Europe/Prague checkpoint, prioritize only:
1. Freeze the current scope and select one canonical renderer; reconcile setup dependencies and pin/checksum model assets.
2. Produce one actual DARK TRACE pilot export from the current approved script/storyboard.
3. Run QC on that exact MP4, add manual visual/audio review, and retain the output plus machine-readable report as evidence.
4. Correct the distribution gate so approval binds to actual file hashes.
5. Keep NOCT Desk at test-only status until isolated real-D1 verification is separately approved and completed.
6. Rebase PR #7 and PR #9 onto the current PR #6 head and rerun their workflows.
7. Keep every content asset DRAFT until the owner approves the exact files and exact platforms.

Do not spend the remaining checkpoint window adding new architecture at the expense of the first real export. If the MP4 cannot be produced and inspected by the checkpoint, report that honestly as a blocked pilot—not as a launch or QC pass.

**No merge, deploy, publish, paid usage, credential change, account connection or destructive action was performed during this refreshed audit.**


## 12. Owner priority clarification — speed AND quality (2026-12-20)

The owner explicitly clarified that FOX MEDIA must optimize for BOTH production speed and maximum achievable output quality. Do not frame this as a trade-off or solve schedule pressure by weakening quality gates.

### Required production-line design

1. Parallelize independent work after the script/story structure is approved: scene planning and asset preparation can proceed alongside voice generation, pronunciation review and sound design.
2. Reuse cached, approved assets, character references, scene templates and validated render settings. Never reuse an asset if its provenance, rights or approval status is unknown.
3. Use a lightweight preview/proxy render for timing, composition, captions and pacing. Preview renders are not final deliverables and must never be treated as QC evidence.
4. Perform one deterministic final render from the approved timeline and approved assets. Avoid repeated full-resolution renders when only metadata, captions or a minor edit needs checking.
5. Automate objective checks (container, codec, dimensions, frame rate, bitrate, audio sample rate, clipping/peaks, black frames, freeze heuristics, subtitle bounds, file integrity); reserve human review for story, factual accuracy, pronunciation, visual coherence, character consistency and perceptual smoothness.
6. Run independent QC stages in parallel where safe, but require every mandatory gate to pass before marking the export READY.
7. Keep a reusable per-episode manifest and cache keys so unchanged assets are not regenerated. Cache invalidation must occur when source prompt, reference, approval, rights status or relevant generation settings change.
8. Track production lead time and quality separately. A faster render is not a quality improvement if it introduces defects; a high score does not justify missing the delivery deadline without an explicit owner decision.

### Instagram delivery profile — provisional, validate with an actual upload

- Vertical 9:16, 1080×1920 master for the organic Reels workflow.
- Target 60 FPS where source animation and motion genuinely support it; never use frame duplication or poor interpolation merely to reach 60 FPS. If a sequence is naturally 30 FPS, document it and do not silently downgrade the project-wide target.
- H.264 High Profile, progressive, 4:2:0, MP4; VBR target up to the current Meta publishing path's accepted limits. Keep bitrate high enough to protect fine illustrated linework and gradients, but do not assume higher bitrate survives platform transcoding.
- AAC stereo, 48 kHz; controlled loudness and true-peak ceiling to be established in the audio QC specification.
- SDR Rec.709 as the predictable default for INK NOIR — RED ACCENT; HDR is not enabled without a tested color-management path and an actual-device review.
- Keep critical titles, captions, NOCT's face and important props inside conservative UI-safe areas; check cover crop separately from the full-screen video.

Instagram's public Help Center minimums and Meta's API publishing constraints are not interchangeable. The actual upload route (manual app upload versus API/scheduler) must be recorded in the release manifest. Validate the first pilot after Instagram processing on a real device; do not claim that a pre-upload MP4 proves post-transcode quality.

### Quality and distribution feedback loop

Do not optimize only for pixel-level technical metrics. Record, per Reel, average watch time, likes per reach and sends/shares per reach, alongside first-second/early retention where available. Treat these as observed outcomes, not guaranteed ranking formulas. Preserve original storytelling and native platform adaptation; do not rely on recycled clips or superficial caption changes.

### Operating rule

**Speed comes from parallel work, caching, previews, reproducible templates and automated checks. Quality comes from approved source assets, deterministic final rendering, factual/editorial review and mandatory export QC. Neither side may bypass the other.**

This is an owner priority clarification, not approval to deploy, publish, spend, change the existing 60 FPS target or relax any approval gate.


## 13. Owner decision: maximize Blender integration under the zero-cost rule (2026-12-20)

The owner wants Blender included as extensively as is practical provided the complete workflow remains free. Treat Blender as a first-class production component to evaluate and integrate, not merely an optional experiment. This is not authorization for paid compute, paid add-ons, paid assets, subscriptions, credits, or cloud upgrades. It is not approval to deploy, publish, merge, or alter credentials.

### Verified current repository state

- The current fox_ink_render.py is a native Python/Pillow frame renderer with FFmpeg output; its imports and documented workflow do not show Blender integration.
- The current fox_render.py is also a native Python/Pillow procedural renderer with FFmpeg output; its documented workflow does not show Blender integration.
- The inspected setup.sh installs Python dependencies and downloads Kokoro model files; it does not install or pin Blender.
- fm001_scenes.py currently builds layered 2D illustrated scenes and camera/parallax animation. It is a useful source for scene/story timing and art direction, but is not a Blender scene.
- Therefore Blender integration is a proposed new capability; it must not be described as already installed, used, benchmarked, or production-ready.

### Target Blender role

Use Blender wherever it provides measurable value without degrading the approved INK NOIR — RED ACCENT art direction:

1. Scene construction and reusable sets: archive rooms, corridors, evidence desks, interiors, exterior environments, reusable props and lighting rigs.
2. NOCT animation support: camera blocking, rig/pose animation, hand/object interaction and secondary motion. Preserve NOCT's approved illustrated identity; use stylized NPR materials, linework, compositing and 2.5D techniques rather than default photorealistic 3D.
3. Camera and motion: dolly, crane, orbit, focus changes, parallax, controlled depth of field, particles, environmental motion and repeatable camera paths.
4. Procedural production: Python-driven scene generation, Geometry Nodes where justified, reusable scene templates, deterministic parameters and batch rendering.
5. Compositing and finishing: render passes, masks, shadows, atmospheric layers, color management and compositing. Keep FFmpeg available for reliable final assembly, encoding, audio, captions and packaging unless a tested Blender-native path is demonstrably better.
6. Asset reuse: build a versioned library of approved .blend scene templates, rigs, materials and props. Cache outputs and invalidate them when source, references, approvals, rights or render settings change.

### Cost and runtime policy

- Blender itself is free/open-source under GPL; use official Blender distributions and built-in features first.
- Do not depend on paid add-ons, commercial asset packs, paid render farms, cloud GPU upgrades, free trials that convert to paid plans, or services requiring payment details.
- A free software licence does not make GPU/CPU compute free. Before selecting a runtime, verify actual quotas, hardware, persistence, execution timeouts, storage and commercial-use terms. Do not assume GitHub Actions or any free cloud tier provides a suitable GPU or unrestricted long renders.
- User's current operating setup is iPhone-first. Do not assume local Blender desktop installation or local rendering is available. Prefer a reproducible headless Linux workflow that Claude/automation can invoke only if an actually available free execution environment is verified.
- Keep a CPU-compatible fallback for preview and small scenes. If only paid GPU resources can meet the target quality/time, report that constraint instead of silently incurring cost.
- Treat external .blend files and embedded scripts as untrusted. Do not enable automatic script execution on arbitrary downloaded files; use reviewed project-owned scripts and controlled asset sources.

### Proposed hybrid pipeline

A. Script/storyboard defines shot IDs, timing, camera intent, character/prop references and visual requirements.
B. Blender Python builds or updates only the affected shots from approved templates.
C. EEVEE is the first benchmark candidate for stylized real-time rendering; Cycles is reserved for shots where its lighting advantage justifies the measured render cost.
D. Blender renders preview frames first. Preview output is never accepted as final QC evidence.
E. Final shot outputs are rendered deterministically with explicit resolution, frame rate, color management, alpha/bit-depth policy and asset manifest.
F. Existing FFmpeg-based pipeline assembles shots with narration, audio, captions and final Instagram encoding, unless controlled benchmarks justify replacing a specific stage.
G. Existing FOX QC checks the final MP4; add Blender-specific scene validation and render-integrity tests. Human review still checks visual consistency, NOCT identity, motion, factual/editorial fit and audio.

### Integration gates and benchmarks

Do not replace either existing renderer immediately. First build one controlled Blender proof-of-capability for a short DARK TRACE shot containing a reusable archive set, a camera move, a stylized NOCT placeholder/approved character asset, one interacting prop and atmospheric motion.

Benchmark against the existing renderer on:
- wall-clock setup time and render time per second of finished video;
- CPU/RAM/GPU requirements and whether the target free runtime actually provides them;
- frame-to-frame stability, motion smoothness and absence of stalls;
- image quality at the same final output resolution and compression;
- consistency with INK NOIR — RED ACCENT and NOCT's approved design;
- cache hit/reuse rate and reproducibility;
- end-to-end time to a QC-passing MP4.

Integrate each Blender capability that passes both quality and zero-cost/runtime gates. Retain the current renderer as a fallback until Blender passes the real MP4 benchmark and integration tests. No production launch claim until an actual export has been inspected.

### Operating principle

Maximize Blender's contribution; do not maximize complexity for its own sake. Use it for reusable environments, animation, camera, lighting, procedural assets and compositing wherever it improves the finished Reel. Keep the pipeline hybrid where FFmpeg/Python remains faster, lighter or more reliable. No paid compute and no quality-gate bypass.


## 14. FOX BLENDER MODULE bootstrap (2026-12-20)

A dedicated Blender module has been added on branch fox-media/blender-module-bootstrap-2026-12-20. It is a proposed proof-of-capability, not a production-ready or executed renderer.

Files added:
- fox-media-pipeline/blender/render_shot.py: headless wrapper, strict config validation, explicit preview/final modes, manifest output; does not install Blender or provision compute.
- fox-media-pipeline/blender/blender_scene.py: procedural archive room, evidence desk/file, crimson evidence thread, camera push-in, restrained cold/warm/red lighting; renders numbered PNG frames and saves a .blend scene.
- fox-media-pipeline/blender/configs/archive_evidence_shot.json: 4-second portrait 1080x1920, 60 FPS EEVEE starter configuration.
- fox-media-pipeline/blender/tests/test_render_shot.py: unit tests for config validation and command construction.
- fox-media-pipeline/blender/README.md: usage, cost limits and required visual/QC gates.
- .github/workflows/blender-module-tests.yml: Python syntax and wrapper unit tests; intentionally does not install Blender or claim to test actual Blender rendering.

Important limitations:
- Blender binary is not installed or verified in the user's iPhone-first environment. No free remote render runtime has yet been confirmed.
- No Blender render, PNG sequence, .blend output or final MP4 has been produced or visually inspected in this work.
- NOCT has not been modelled; this first scene intentionally avoids inventing his approved design or object-handling choreography.
- This branch does not alter setup.sh, either existing renderer, publication controls or deployment configuration.
- Preview is 25% resolution and is never final QC evidence. The final image sequence must be assembled with FFmpeg and pass FOX QC plus human review.

Next validation sequence: allow the wrapper-only CI to run; resolve any failures; then locate a genuinely free, policy-compliant headless Blender runtime with sufficient storage/time/hardware. Render the preview, inspect frames, then render final only after preview approval. Benchmark against the existing renderer for time per finished second, image quality, smoothness and total QC-passing delivery time.


## 15. FOX COMPUTE MESH core implementation and provider review (2026-12-21)

A local/test-only compute scheduler core has been added in the FOX COMPUTE MESH draft PR. It is not a connected cloud render network.

Implemented:
- Fail-closed provider policy, including provider approval state, workload capability, data classification, commercial-use and automation gates, no payment method/trial/overage, third-party worker processing approval, and non-monetary contribution availability.
- Deterministic provider selection, bounded retries, provider failover, idempotent task submission, and completed-chunk preservation.
- Optional SQLite task persistence, restart restoration, durable audit events, and expiring exclusive worker leases integrated into stateful scheduler dispatch; stale worker checkpoint submissions are rejected.
- Local artifact verification against actual file bytes, with path traversal and symlink rejection.
- SheepIt Blender scene preflight and Blender-side asset inventory probe. These do not connect to or upload to the service.
- CI on commit 98d5496134311518f68145a8a465d4559ce07df4 passed syntax/registry validation and 28 unit tests. The CI does not run Blender or connect to a provider.

Provider decisions:
- Kaggle is disqualified for DARK TRACE commercial production rendering. Current Kaggle Terms describe use as personal non-commercial; recent Kaggle staff guidance says image-generation services and compute farming are not appropriate for its free compute. Do not build or activate a Kaggle render worker for this workload.
- SheepIt is the best Blender-specific candidate found, but remains disabled. It uses points earned by contributing compute; projects can pause when point balance goes sufficiently negative; scene files/frames are distributed to community worker machines; and arbitrary owner render scripts are not executed. The current procedural scene must be baked into a self-contained .blend. Owner has no authorized worker computer at this stage, and no private NOCT/project assets are approved for third-party processing.
- Google Colab Free remains restricted/unapproved for unattended commercial production. Oracle Always Free remains a CPU-only candidate requiring billing and terms verification. GitHub Actions remains CI-only. NVIDIA Brev is not a guaranteed free compute provider.

Current limitations:
- No provider is connected or active.
- SQLite is a local single-coordinator store, not a distributed database.
- Live provider worker adapters and remote execution are not implemented; integrated lease handling currently applies to the local scheduler core only.
- Remote artifact download/provenance and real distributed execution are not implemented.
- No Blender runtime/render or MP4 has been produced.
- PR #11 remains draft and unmerged.

Next gate: resolve a policy-compliant Blender scene creation and execution route; test SheepIt only with a disposable non-confidential project after contribution feasibility and owner approval for third-party processing; implement a provider adapter only if current terms, data exposure, cost, and integration are acceptable. No paid fallback.
