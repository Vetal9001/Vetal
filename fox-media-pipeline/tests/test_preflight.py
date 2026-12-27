import json
import tempfile
import unittest
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from preflight import check


class LaunchPreflightTests(unittest.TestCase):
    def make_root(self, root):
        for rel in (
            "fox-media-pipeline/pipeline/fox_ink_render.py",
            "fox-media-pipeline/pipeline/fox_voice.py",
            "fox-media-pipeline/pipeline/fox_qc.py",
            "fox-media-pipeline/pipeline/ink.py",
            "fox-media-pipeline/pipeline/fm001_scenes.py",
            "fox-media-pipeline/registry.csv",
        ):
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("# fixture", encoding="utf-8")
        scripts = root / "fox-media-pipeline/scripts"
        scripts.mkdir(parents=True, exist_ok=True)
        for ident in ("FM-001", "FM-002"):
            (scripts / f"{ident}.json").write_text(json.dumps({
                "id": ident, "scenes": [{"key": "HOOK", "text": "A test line."}],
                "sources": ["source"], "post": {"caption": "caption"}
            }), encoding="utf-8")
        fonts = root / "fox-media/brand/fonts"
        fonts.mkdir(parents=True, exist_ok=True)
        for name in ("Oswald.ttf", "SpecialElite-Regular.ttf"):
            (fonts / name).write_bytes(b"font fixture")
        video = root / "fox-media/videos/FM-001-v4-test03/FM-001.mp4"
        video.parent.mkdir(parents=True, exist_ok=True)
        video.write_bytes(b"mp4 fixture")

    def test_missing_runtime_assets_are_reported_as_blockers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_root(root)
            with patch("preflight.shutil.which", return_value="/usr/bin/tool"):
                result = check(root, "/missing/model.onnx", "/missing/voices.bin")
            names = {x["name"]: x for x in result["checks"]}
            self.assertEqual(result["status"], "BLOCKED")
            self.assertEqual(names["model"]["status"], "BLOCKER")
            self.assertEqual(names["voice-pack"]["status"], "BLOCKER")
            self.assertEqual(names["Natural Earth map data"]["status"], "BLOCKER")

    def test_invalid_script_is_a_blocker(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_root(root)
            (root / "fox-media-pipeline/scripts/FM-001.json").write_text("{bad", encoding="utf-8")
            result = check(root, "/missing/model.onnx", "/missing/voices.bin")
            item = next(x for x in result["checks"] if x["name"].endswith("FM-001.json"))
            self.assertEqual(item["status"], "BLOCKER")

    def test_missing_final_video_is_not_hidden_by_registry_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_root(root)
            (root / "fox-media/videos/FM-001-v4-test03/FM-001.mp4").unlink()
            result = check(root, "/missing/model.onnx", "/missing/voices.bin")
            item = next(x for x in result["checks"] if x["name"] == "FM-001 final MP4 in repository")
            self.assertEqual(item["status"], "BLOCKER")
            self.assertIn("no tracked MP4", item["detail"])

    def test_missing_cli_tools_are_blockers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_root(root)
            with patch("preflight.shutil.which", return_value=None):
                result = check(root, "/missing/model.onnx", "/missing/voices.bin")
            self.assertTrue(all(x["status"] == "BLOCKER" for x in result["checks"] if x["name"].startswith("tool:")))


if __name__ == "__main__":
    unittest.main()
