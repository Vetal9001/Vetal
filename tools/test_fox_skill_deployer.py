from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from tools import fox_skill_deployer as deployer


class SkillDeployerTests(unittest.TestCase):
    def test_build_release_writes_import_zip_and_integrity_metadata(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            skills = root / "skills"
            skill = skills / "example-skill"
            skill.mkdir(parents=True)
            (skill / "SKILL.md").write_text(
                "---\nname: example-skill\ndescription: A test skill.\n---\n\n# Test\n",
                encoding="utf-8",
            )
            output = root / "release"
            with patch.object(deployer.packager, "collect_skills", return_value=[skill]), \
                 patch.object(deployer.packager, "build_zip", side_effect=lambda out: _zip_skill(out, skill)):
                manifest = deployer.build_release(output)

            archive = output / "fox-media-skills.zip"
            self.assertTrue(archive.is_file())
            with zipfile.ZipFile(archive) as bundle:
                self.assertIsNone(bundle.testzip())
                self.assertIn("example-skill/SKILL.md", bundle.namelist())
            expected = hashlib.sha256(archive.read_bytes()).hexdigest()
            self.assertEqual(manifest["sha256"], expected)
            self.assertEqual(manifest["skill_count"], 1)
            self.assertFalse(manifest["installation"]["automatic_account_install"])
            saved = json.loads((output / "fox-media-skills-manifest.json").read_text())
            self.assertEqual(saved["sha256"], expected)
            self.assertIn(expected, (output / "fox-media-skills.zip.sha256").read_text())

    def test_invalid_skill_blocks_release(self):
        with tempfile.TemporaryDirectory() as temp:
            skill = Path(temp) / "broken"
            skill.mkdir()
            with patch.object(deployer.packager, "collect_skills", return_value=[skill]):
                with self.assertRaises(ValueError):
                    deployer.build_release(Path(temp) / "release")

    def test_empty_skill_set_blocks_release(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(deployer.packager, "collect_skills", return_value=[]):
                with self.assertRaises(ValueError):
                    deployer.build_release(Path(temp) / "release")


def _zip_skill(output: Path, skill: Path) -> int:
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.write(skill / "SKILL.md", "example-skill/SKILL.md")
    return 1


if __name__ == "__main__":
    unittest.main()
