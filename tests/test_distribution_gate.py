import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("distribution_gate", ROOT / "tools" / "distribution_gate.py")
gate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gate)


def valid_manifest(platform="youtube_shorts"):
    return {
        "release_id": "DT-PILOT-001",
        "status": "AWAITING_OWNER_APPROVAL",
        "assets": [{
            "platform": platform, "file": "exports/asset.mp4",
            "caption": "A verified mystery.", "title": "The Missing Signal",
            "source_dossier": "DT-RESEARCH-001", "file_exists": True,
            "qc_status": "PASS", "rights_status": "PASS", "factual_status": "PASS"
        }]
    }


class DistributionGateTests(unittest.TestCase):
    def test_valid_review_batch_passes_without_approval(self):
        self.assertEqual(gate.validate_manifest(valid_manifest()), [])

    def test_telegram_channel_and_group_are_supported_targets(self):
        for platform in ("telegram_channel", "telegram_group"):
            with self.subTest(platform=platform):
                self.assertEqual(gate.validate_manifest(valid_manifest(platform)), [])

    def test_unknown_platform_is_rejected(self):
        self.assertTrue(any("unsupported" in e for e in gate.validate_manifest(valid_manifest("telegram_dm"))))

    def test_missing_export_fails_closed(self):
        data = valid_manifest()
        data["assets"][0]["file_exists"] = False
        self.assertTrue(any("file_exists" in e for e in gate.validate_manifest(data)))

    def test_unknown_qc_never_passes(self):
        data = valid_manifest()
        data["assets"][0]["qc_status"] = "UNKNOWN"
        self.assertTrue(any("QC must be PASS" in e for e in gate.validate_manifest(data)))

    def test_missing_rights_or_fact_check_blocks(self):
        for field in ("rights_status", "factual_status"):
            data = valid_manifest()
            data["assets"][0][field] = "UNKNOWN"
            self.assertTrue(gate.validate_manifest(data), field)

    def test_duplicate_platform_is_rejected(self):
        data = valid_manifest()
        data["assets"].append(dict(data["assets"][0]))
        self.assertTrue(any("duplicate platform" in e for e in gate.validate_manifest(data)))

    def test_approval_is_bound_to_exact_manifest_and_targets(self):
        data = valid_manifest()
        data["status"] = "APPROVED_FOR_MANUAL_PUBLISH"
        data["approval"] = {
            "approved": True,
            "approved_by": "owner",
            "approved_at": "2026-12-20T21:00:00+01:00",
            "release_digest": gate.canonical_digest(data),
            "target_platforms": ["youtube_shorts"]
        }
        self.assertEqual(gate.validate_manifest(data), [])
        data["assets"][0]["caption"] = "Changed after approval"
        self.assertTrue(any("digest" in e for e in gate.validate_manifest(data)))

    def test_approval_target_list_must_include_telegram_exactly(self):
        data = valid_manifest("telegram_channel")
        data["status"] = "APPROVED_FOR_MANUAL_PUBLISH"
        data["approval"] = {
            "approved": True, "approved_by": "owner",
            "approved_at": "2026-12-20T21:00:00+01:00",
            "release_digest": gate.canonical_digest(data),
            "target_platforms": []
        }
        self.assertTrue(any("target_platforms" in e for e in gate.validate_manifest(data)))

    def test_approval_cannot_add_unreviewed_target(self):
        data = valid_manifest()
        data["status"] = "APPROVED_FOR_MANUAL_PUBLISH"
        data["approval"] = {
            "approved": True, "approved_by": "owner",
            "approved_at": "2026-12-20T21:00:00+01:00",
            "release_digest": gate.canonical_digest(data),
            "target_platforms": ["instagram_reels", "youtube_shorts"]
        }
        self.assertTrue(any("target_platforms" in e for e in gate.validate_manifest(data)))

    def test_approval_is_not_accepted_before_approval_state(self):
        data = valid_manifest()
        data["approval"] = {"approved": True}
        self.assertTrue(any("approval must be absent" in e for e in gate.validate_manifest(data)))

    def test_malformed_json_is_handled_by_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text("{", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(ROOT / "tools" / "distribution_gate.py"), str(path)],
                capture_output=True, text=True
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("BLOCKED", result.stderr)


if __name__ == "__main__":
    unittest.main()
