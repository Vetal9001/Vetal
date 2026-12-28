import tempfile
import unittest
from pathlib import Path
from finish_shot import FinishingError, validate_manifest, build_ffmpeg_command

BASE = {
    "shot_id": "S001",
    "fps": 60,
    "frame_count": 240,
    "width": 1080,
    "height": 1920,
    "input_dir": "frames",
    "input_pattern": "frame_%06d.png",
    "output_dir": "out",
}


class FinishingTests(unittest.TestCase):
    def test_valid_manifest(self):
        validate_manifest(BASE)

    def test_requires_input_dir(self):
        manifest = {k: v for k, v in BASE.items() if k != "input_dir"}
        with self.assertRaises(FinishingError):
            validate_manifest(manifest)

    def test_rejects_non_60fps(self):
        with self.assertRaises(FinishingError):
            validate_manifest({**BASE, "fps": 30})

    def test_rejects_boolean_dimensions(self):
        with self.assertRaises(FinishingError):
            validate_manifest({**BASE, "width": True})

    def test_rejects_unsafe_pattern(self):
        with self.assertRaises(FinishingError):
            validate_manifest({**BASE, "input_pattern": "../frame_%06d.png"})

    def test_rejects_output_path_escape(self):
        from finish_shot import _safe_child
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            with self.assertRaises(FinishingError):
                _safe_child(root, "../outside", "output_dir")

    def test_rejects_landscape(self):
        with self.assertRaises(FinishingError):
            validate_manifest({**BASE, "width": 1920, "height": 1080})

    def test_rejects_path_in_pattern(self):
        with self.assertRaises(FinishingError):
            build_ffmpeg_command(
                "ffmpeg",
                {**BASE, "input_pattern": "../x_%06d.png"},
                Path("/tmp"),
                Path("/tmp/out"),
            )

    def test_rejects_extreme_grade(self):
        with self.assertRaises(FinishingError):
            build_ffmpeg_command(
                "ffmpeg",
                {**BASE, "grade": {"contrast": 9}},
                Path("/tmp"),
                Path("/tmp/out"),
            )


if __name__ == "__main__":
    unittest.main()
