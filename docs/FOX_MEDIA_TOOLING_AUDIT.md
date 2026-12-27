# FOX MEDIA tooling audit — Skills, context, design system, and pipeline

**Audit date:** 2026-12-20  
**Repository baseline:** `master` at `bfd2190a8c38929659dddf5ce7ee9c995f55f80f`  
**Scope:** compare the existing repository with the Skill Library / Installer / Design MD / Project Context / Skill Verification concepts raised in the owner-provided reference video.

## Findings on the baseline
- The default branch contains the Python render pipeline and scripts, but no project `.claude/skills/`, root `CLAUDE.md`, dedicated design source, or compact project-context source.
- The repo contains two renderers. `fox_ink_render.py` uses Kokoro model timings and attempts PocketSphinx forced alignment against the finished mix; `fox_render.py` estimates word timing from text length and scene duration. They are not equivalent.
- The pipeline README describes `fox_ink_render.py`, while `setup.sh` comments show `fox_render.py`; the active entry point is ambiguous.
- `fox_voice.py` imports PocketSphinx for forced alignment, while the baseline setup script does not install it.
- PR #3 is an unmerged architecture/backlog documentation proposal; PR #4 is a separate unmerged QC hardening and tests proposal; PR #5 is a draft execution sprint. None should be represented as merged into master.
- The default branch is a backup copy of the pipeline, not evidence of an end-to-end production deployment.

## Implemented in this proposal
1. Four focused, progressively disclosed Skills: orchestration, factual/visual research, story production, and QC.
2. `FOX_MEDIA_PROJECT_CONTEXT.md`: compact durable project facts and owner constraints.
3. `FOX_MEDIA_DESIGN.md`: DARK TRACE / NOCT art direction and review checklist.
4. Root `CLAUDE.md`: Claude Code entrypoint and strict repository rules.
5. Standard-library Skill validator/ZIP packager and unit tests. ZIP layout places skill folders at archive root for manual upload.
6. Setup/documentation correction: install PocketSphinx for the existing forced-alignment path and clarify renderer differences.

## Platform limitation — important
- `.claude/skills/` is the project-local convention for Claude Code.
- claude.ai custom Skills are uploaded as ZIP files on supported plans with code execution enabled. This repository does not have permission to install Skills into the user's Claude account or iPhone app.
- Use `python tools/package_claude_skills.py` to build the ZIP, then upload it manually in Claude's Skills interface. Do not claim that a GitHub commit automatically installs a Skill into Claude mobile.
- The packager is not a third-party Skill marketplace or remote installer. It packages only this repository's reviewed Skills.

## What was deliberately not added
- No external memory database or Claude-Mem service: FOX MEMORY remains excluded/deferred.
- No unreviewed third-party Skill downloads or auto-execution.
- No paid service, API, model, hosting, or credits.
- No automatic account installation, production monitoring, publication, deployment, or merge.
- No deletion of either renderer. The caption-accurate path needs real comparative export evidence before deprecating the alternative.

## Verification to run
```bash
python -m unittest tools.test_package_claude_skills -v
python tools/package_claude_skills.py --validate
python tools/package_claude_skills.py --output /tmp/fox-media-skills.zip
```

A successful packaging test proves only that the Skill files validate and can be packaged. It does not prove that Claude mobile has imported them or that each Skill triggers correctly in a real Claude session.
