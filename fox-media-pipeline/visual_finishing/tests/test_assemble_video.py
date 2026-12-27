import unittest
from pathlib import Path
from assemble_video import AssemblyError, validate_manifest, build_command

BASE = {
    "shot_id": "NOCT-S001",
    "fps": 60,
    "width": 1080,
    "height": 1920,
    "frame_count": 360,
    "start_number": 1,
    "frames_dir": "frames",
    "frame_pattern": "frame_%06d.png",
    "audio_file": "audio/narration.wav",
    "output_file": "out/final.mp4",
}


class AssemblyTests(unittest.TestCase):
    def test_valid_manifest(self):
        validate_manifest(BASE)

    def test_rejects_30fps(self):
        with self.assertRaises(AssemblyError):
            validate_manifest({**BASE, "fps": 30})

    def test_rejects_wrong_aspect(self):
        with self.assertRaises(AssemblyError):
            validate_manifest({**BASE, "width": 1920, "height": 1080})

    def test_rejects_non_png_pattern(self):
        with self.assertRaises(AssemblyError):
            validate_manifest({**BASE, "frame_pattern": "../frame_%06d.jpg"})

    def test_builds_h264_aac_command(self):
        cmd = build_command("ffmpeg", BASE, Path("/job/frames"), Path("/job/audio.wav"), Path("/job/out.mp4"))
        self.assertIn("libx264", cmd)
        self.assertIn("aac", cmd)
        self.assertIn("48000", cmd)
        self.assertIn("60", cmd)

    def test_rejects_path_escape(self):
        with self.assertRaises(AssemblyError):
            from assemble_video import safe_child
            safe_child(Path("/tmp/job"), "../outside", "frames_dir")


if __name__ == "__main__":
    unittest.main()
