"""Pure tests for the SheepIt project preflight."""
import tempfile
import unittest
from pathlib import Path

from compute_mesh.sheepit_preflight import validate_manifest


class SheepItPreflightTests(unittest.TestCase):
    def manifest(self, project):
        return {
            "project_path": str(project),
            "render_engine": "BLENDER_EEVEE_NEXT",
            "frame_start": 1,
            "frame_end": 240,
            "fps": 60,
            "resolution_x": 1080,
            "resolution_y": 1920,
            "missing_assets": [],
            "unpacked_assets": [],
            "uses_custom_render_script": False,
        }

    def test_accepts_valid_self_contained_project_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "scene.blend"
            project.write_bytes(b"blend")
            self.assertEqual(validate_manifest(self.manifest(project)), [])

    def test_rejects_missing_project_and_unsupported_engine(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = self.manifest(Path(tmp) / "missing.blend")
            data["render_engine"] = "UNKNOWN"
            errors = validate_manifest(data)
            self.assertTrue(any("existing .blend" in item for item in errors))
            self.assertTrue(any("render engine" in item for item in errors))

    def test_rejects_noncompliant_fps_and_portrait_dimensions(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "scene.blend"
            project.write_bytes(b"blend")
            data = self.manifest(project)
            data["fps"] = 30
            data["resolution_x"] = 1920
            data["resolution_y"] = 1080
            errors = validate_manifest(data)
            self.assertTrue(any("60 FPS" in item for item in errors))
            self.assertTrue(any("1080x1920" in item for item in errors))

    def test_rejects_unpacked_missing_assets_and_custom_script(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "scene.blend"
            project.write_bytes(b"blend")
            data = self.manifest(project)
            data["missing_assets"] = [{"name": "texture"}]
            data["unpacked_assets"] = [{"name": "font"}]
            data["uses_custom_render_script"] = True
            errors = validate_manifest(data)
            self.assertEqual(len(errors), 3)


if __name__ == "__main__":
    unittest.main()
