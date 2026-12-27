#!/usr/bin/env python3
"""Validate project Skills and package them for manual import into claude.ai.

Standard-library only. The ZIP contains skill folders at its root, each with SKILL.md.
This does not install Skills into a user's Claude account or iPhone app.
"""
from __future__ import annotations

import argparse
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS_DIR = ROOT / ".claude" / "skills"
NAME_RE = re.compile(r"^[a-z0-9-]{1,64}$")
FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.S)


def validate_skill(skill_dir: Path) -> list[str]:
    errors: list[str] = []
    name = skill_dir.name
    skill_file = skill_dir / "SKILL.md"
    if not NAME_RE.fullmatch(name):
        errors.append(f"{skill_dir}: invalid folder name")
    if not skill_file.is_file():
        return errors + [f"{skill_dir}: missing SKILL.md"]
    text = skill_file.read_text(encoding="utf-8")
    match = FRONTMATTER_RE.match(text)
    if not match:
        return errors + [f"{skill_file}: missing YAML frontmatter"]
    fields = {}
    for line in match.group(1).splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip().strip('"').strip("'")
    if fields.get("name") != name:
        errors.append(f"{skill_file}: name must match folder name")
    if not NAME_RE.fullmatch(fields.get("name", "")):
        errors.append(f"{skill_file}: invalid name field")
    description = fields.get("description", "")
    if not description or len(description) > 1024 or "<" in description or ">" in description:
        errors.append(f"{skill_file}: invalid description")
    if len(text.splitlines()) > 500:
        errors.append(f"{skill_file}: exceeds 500 lines")
    return errors


def collect_skills(skills_dir: Path = SKILLS_DIR) -> list[Path]:
    return sorted(p for p in skills_dir.iterdir() if p.is_dir() and not p.name.startswith("_"))


def build_zip(output: Path, skills_dir: Path = SKILLS_DIR) -> int:
    skills = collect_skills(skills_dir)
    if not skills:
        raise ValueError("No Skills found")
    errors = [error for folder in skills for error in validate_skill(folder)]
    if errors:
        raise ValueError("\n".join(errors))
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for folder in skills:
            for file in sorted(folder.rglob("*")):
                if file.is_file():
                    archive.write(file, file.relative_to(skills_dir).as_posix())
    return len(skills)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--validate", action="store_true")
    parser.add_argument("--output", type=Path, default=ROOT / "dist" / "fox-media-skills.zip")
    args = parser.parse_args()
    skills = collect_skills()
    errors = [error for folder in skills for error in validate_skill(folder)]
    if errors:
        print("\n".join(errors))
        return 1
    print(f"Validated {len(skills)} Skills.")
    if not args.validate:
        count = build_zip(args.output)
        print(f"Created {args.output} with {count} Skills.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
