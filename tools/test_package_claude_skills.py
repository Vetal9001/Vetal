import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from package_claude_skills import build_zip, validate_skill


class SkillPackagingTests(unittest.TestCase):
    def make_skill(self, root, name="demo-skill", body=None):
        folder = root / name
        folder.mkdir()
        (folder / "SKILL.md").write_text(
            body or f"---\nname: {name}\ndescription: Do a demo task when asked to demo it.\n---\n\n# Demo\n",
            encoding="utf-8",
        )
        return folder

    def test_valid_skill_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = self.make_skill(Path(tmp))
            self.assertEqual(validate_skill(folder), [])

    def test_folder_and_frontmatter_name_must_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = self.make_skill(Path(tmp), body="---\nname: wrong-name\ndescription: A valid description.\n---\n")
            self.assertTrue(any("match folder" in e for e in validate_skill(folder)))

    def test_missing_skill_file_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "empty-skill"
            folder.mkdir()
            self.assertTrue(any("missing SKILL.md" in e for e in validate_skill(folder)))

    def test_invalid_description_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = self.make_skill(Path(tmp), body="---\nname: demo-skill\ndescription: <bad>\n---\n")
            self.assertTrue(any("invalid description" in e for e in validate_skill(folder)))

    def test_zip_contains_skill_folders_at_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_skill(root, "alpha-skill")
            self.make_skill(root, "beta-skill")
            archive = root / "skills.zip"
            self.assertEqual(build_zip(archive, root), 2)
            with zipfile.ZipFile(archive) as zf:
                self.assertEqual(set(zf.namelist()), {
                    "alpha-skill/SKILL.md", "beta-skill/SKILL.md"
                })


if __name__ == "__main__":
    unittest.main()
