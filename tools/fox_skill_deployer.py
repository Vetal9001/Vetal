#!/usr/bin/env python3
"""Build a verified, reproducible handoff bundle for Claude Skills.

This prepares an import ZIP and integrity metadata. It does NOT install Skills
into a claude.ai account; personal-account import remains a user action.
Standard-library only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import package_claude_skills as packager  # noqa: E402


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_release(output_dir: Path) -> dict:
    skills = packager.collect_skills()
    errors = [error for folder in skills for error in packager.validate_skill(folder)]
    if not skills:
        errors.append("No Skills found")
    if errors:
        raise ValueError("\n".join(errors))

    output_dir.mkdir(parents=True, exist_ok=True)
    archive = output_dir / "fox-media-skills.zip"
    count = packager.build_zip(archive)
    with zipfile.ZipFile(archive) as bundle:
        bad_member = bundle.testzip()
        if bad_member:
            raise ValueError(f"ZIP integrity check failed at {bad_member}")

    digest = sha256(archive)
    (output_dir / "fox-media-skills.zip.sha256").write_text(
        f"{digest}  {archive.name}\n", encoding="utf-8"
    )
    manifest = {
        "package": "FOX MEDIA Claude Skills",
        "format": "claude.ai custom Skills ZIP",
        "skill_count": count,
        "skills": [folder.name for folder in skills],
        "archive": archive.name,
        "sha256": digest,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "installation": {
            "automatic_account_install": False,
            "required_user_action": (
                "Upload this ZIP in Claude Settings > Capabilities > Skills "
                "(or Customize > Skills > Upload a skill, depending on UI)."
            ),
        },
    }
    (output_dir / "fox-media-skills-manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist" / "fox-skill-release")
    args = parser.parse_args()
    try:
        manifest = build_release(args.output_dir)
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(manifest, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
