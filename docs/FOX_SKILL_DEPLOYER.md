# FOX SKILL DEPLOYER

## Purpose

Create a repeatable, validated handoff package for the repository's Claude Agent Skills with integrity metadata. The deployer reduces manual preparation and prevents stale or malformed ZIP handoffs.

## What is automated

1. Validate every Skill folder and its `SKILL.md` frontmatter using the existing package validator.
2. Build the Claude-compatible ZIP with Skill directories at the archive root.
3. Re-open and integrity-test the ZIP.
4. Calculate SHA-256 and write a checksum sidecar.
5. Write a JSON manifest with Skill names, count, package hash, and the required import action.
6. Publish the release files as a GitHub Actions artifact.

## What is not automated

This workflow does not install Skills into a personal claude.ai account. Anthropic's supported personal-account route is uploading the ZIP through Claude's Skills settings. The deployer deliberately does not use a Claude API key, browser password, cookie, or paid API. Claude Code can use repository Skills directly when the repository is opened in a compatible Claude Code environment; that is separate from installing Skills in the Claude mobile app/account.

## Local use

From the repository root:

```bash
python -m unittest tools.test_package_claude_skills tools.test_fox_skill_deployer -v
python tools/package_claude_skills.py --validate
python tools/fox_skill_deployer.py --output-dir dist/fox-skill-release
```

Expected output files:

- `fox-media-skills.zip` — upload this in Claude Skills settings.
- `fox-media-skills.zip.sha256` — integrity checksum.
- `fox-media-skills-manifest.json` — package contents and import instructions.

## GitHub Actions

Workflow: `.github/workflows/fox-media-skill-deployer.yml`.

It runs on pull requests affecting Skills/deployer files, pushes to the deployer branch, and manual `workflow_dispatch`. It uploads a 30-day artifact. Permissions are read-only. No secrets or paid services are required.

## Safety and release policy

- Artifact creation is not installation, activation, merge, deployment, or publication.
- Review the ZIP contents and manifest before uploading.
- The owner controls the final import and enables Skills in Claude.
- Never claim the Skill is active until it is visible/enabled in the user's Claude account and a test invocation succeeds.
- Do not store Claude credentials or personal voice data in GitHub.
