import unittest
from pathlib import Path
from sound_design import SoundDesignError, validate_manifest, build_command

BASE = {
    "shot_id": "DT-S001",
    "tracks": [
        {"role": "voice", "path": "audio/voice.wav", "gain_db": 0},
        {"role": "music", "path": "audio/music.wav", "gain_db": -20},
        {"role": "ambience", "path": "audio/room.wav", "gain_db": -24, "start_ms": 500},
        {"role": "sfx", "path": "audio/hit.wav", "gain_db": -14, "start_ms": 1200},
    ],
}

class SoundDesignTests(unittest.TestCase):
    def test_valid_manifest(self):
        validate_manifest(BASE)

    def test_requires_exactly_one_voice(self):
        with self.assertRaises(SoundDesignError):
            validate_manifest({**BASE, "tracks": BASE["tracks"][1:]})

    def test_rejects_unknown_role(self):
        with self.assertRaises(SoundDesignError):
            validate_manifest({**BASE, "tracks": [BASE["tracks"][0], {"role": "noise", "path": "x.wav"}]})

    def test_rejects_path_escape(self):
        with self.assertRaises(SoundDesignError):
            validate_manifest({**BASE, "tracks": [{"role": "voice", "path": "../voice.wav"}]})

    def test_rejects_excessive_gain(self):
        with self.assertRaises(SoundDesignError):
            validate_manifest({**BASE, "tracks": [{"role": "voice", "path": "v.wav", "gain_db": 20}]})

    def test_builds_voice_ducking_and_loudness_chain(self):
        # Build graph with a fake root; file checks are covered by run().
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for name in ("voice.wav", "music.wav"):
                (root / name).write_bytes(b"test")
            manifest = {"shot_id": "S1", "tracks": [
                {"role": "voice", "path": "voice.wav"},
                {"role": "music", "path": "music.wav", "gain_db": -20},
            ]}
            command = build_command("ffmpeg", manifest, root, root / "mix.wav")
            graph = command[command.index("-filter_complex") + 1]
            self.assertIn("sidechaincompress", graph)
            self.assertIn("loudnorm", graph)
            self.assertIn("48000", command)

if __name__ == "__main__":
    unittest.main()
