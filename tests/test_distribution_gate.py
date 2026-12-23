import hashlib
import importlib.util
import json
import subprocess
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("distribution_gate", ROOT / "tools" / "distribution_gate.py")
gate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gate)


CONTENT = b"real exported video bytes"
RELEASE_DIR = tempfile.TemporaryDirectory()
(Path(RELEASE_DIR.name) / "exports").mkdir()
(Path(RELEASE_DIR.name) / "exports" / "asset.mp4").write_bytes(CONTENT)


def check(data):
    return gate.validate_manifest(data, Path(RELEASE_DIR.name))


def valid_manifest(platform="youtube_shorts"):
    return {
        "release_id": "DT-PILOT-001",
        "status": "AWAITING_OWNER_APPROVAL",
        "assets": [{
            "platform": platform, "file": "exports/asset.mp4",
            "sha256": hashlib.sha256(CONTENT).hexdigest(), "size_bytes": len(CONTENT),
            "caption": "A verified mystery.", "title": "The Missing Signal",
            "source_dossier": "DT-RESEARCH-001", "file_exists": True,
            "qc_status": "PASS", "rights_status": "PASS", "factual_status": "PASS"
        }]
    }


class DistributionGateTests(unittest.TestCase):
    def test_valid_review_batch_passes_without_approval(self):
        self.assertEqual(check(valid_manifest()), [])

    def test_telegram_channel_and_group_are_supported_targets(self):
        for platform in ("telegram_channel", "telegram_group"):
            with self.subTest(platform=platform):
                self.assertEqual(check(valid_manifest(platform)), [])

    def test_unknown_platform_is_rejected(self):
        self.assertTrue(any("unsupported" in e for e in check(valid_manifest("telegram_dm"))))

    def test_missing_export_fails_closed(self):
        data = valid_manifest()
        data["assets"][0]["file_exists"] = False
        self.assertTrue(any("file_exists" in e for e in check(data)))

    def test_unknown_qc_never_passes(self):
        data = valid_manifest()
        data["assets"][0]["qc_status"] = "UNKNOWN"
        self.assertTrue(any("QC must be PASS" in e for e in check(data)))

    def test_missing_rights_or_fact_check_blocks(self):
        for field in ("rights_status", "factual_status"):
            data = valid_manifest()
            data["assets"][0][field] = "UNKNOWN"
            self.assertTrue(check(data), field)

    def test_duplicate_platform_is_rejected(self):
        data = valid_manifest()
        data["assets"].append(dict(data["assets"][0]))
        self.assertTrue(any("duplicate platform" in e for e in check(data)))

    def test_approval_requires_a_cryptographic_owner_signature(self):
        data = valid_manifest()
        data["status"] = "APPROVED_FOR_MANUAL_PUBLISH"
        data["approval"] = {
            "approved": True, "approved_by": "Vetal9001", "owner_identity": "Vetal9001",
            "approved_at": "2026-12-20T21:00:00+01:00",
            "release_digest": gate.canonical_digest(data),
            "target_platforms": ["youtube_shorts"]
        }
        self.assertTrue(any("cryptographic owner signature" in e for e in check(data)))
        data["assets"][0]["caption"] = "Changed after approval"
        self.assertTrue(any("digest" in e for e in check(data)))

    def test_approval_target_list_must_include_telegram_exactly(self):
        data = valid_manifest("telegram_channel")
        data["status"] = "APPROVED_FOR_MANUAL_PUBLISH"
        data["approval"] = {
            "approved": True, "approved_by": "owner",
            "approved_at": "2026-12-20T21:00:00+01:00",
            "release_digest": gate.canonical_digest(data),
            "target_platforms": []
        }
        self.assertTrue(any("target_platforms" in e for e in check(data)))

    def test_approval_cannot_add_unreviewed_target(self):
        data = valid_manifest()
        data["status"] = "APPROVED_FOR_MANUAL_PUBLISH"
        data["approval"] = {
            "approved": True, "approved_by": "owner",
            "approved_at": "2026-12-20T21:00:00+01:00",
            "release_digest": gate.canonical_digest(data),
            "target_platforms": ["instagram_reels", "youtube_shorts"]
        }
        self.assertTrue(any("target_platforms" in e for e in check(data)))

    def test_approval_is_not_accepted_before_approval_state(self):
        data = valid_manifest()
        data["approval"] = {"approved": True}
        self.assertTrue(any("approval must be absent" in e for e in check(data)))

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


class FileIntegrityTests(unittest.TestCase):
    """QB-03: approval must be bound to the real file. All checks go through the real CLI of the gate."""

    def setUp(self):
        if not shutil.which("ssh-keygen"):
            self.skipTest("OpenSSH ssh-keygen is required for cryptographic approval tests")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        (self.dir / "exports").mkdir()
        self.file = self.dir / "exports" / "asset.mp4"
        self.file.write_bytes(CONTENT)
        self.manifest = self.dir / "release.json"
        self.log = self.dir / "release.json.audit.jsonl"
        self.identity = "Vetal9001"
        self.key = self.dir / "owner_ed25519"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(self.key)], check=True)
        public = self.key.with_suffix(".pub").read_text(encoding="utf-8").split()
        self.allowed_signers = self.dir / "allowed_signers"
        self.allowed_signers.write_text(f"{self.identity} {public[0]} {public[1]}\n", encoding="utf-8")
        self.manifest.write_text(json.dumps(valid_manifest()), encoding="utf-8")

    def run_gate(self, *args):
        return subprocess.run([sys.executable, str(ROOT / "tools" / "distribution_gate.py"), str(self.manifest),
                               "--allowed-signers", str(self.allowed_signers), *args],
                              capture_output=True, text=True)

    def approve(self, key=None):
        result = self.run_gate("--approve", "--owner-identity", self.identity,
                               "--signing-key", str(key or self.key))
        for line in result.stdout.splitlines():
            if line.startswith("APPROVAL RECORD: "):
                self.record = line.split(": ", 1)[1]
        return result

    def validate(self, record=None):
        record = record or getattr(self, "record", None)
        return self.run_gate(*(["--expect-record", record] if record else []))

    def assert_blocked(self, result, text):
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(text, result.stderr)

    def test_signed_owner_identity_cannot_be_relabelled(self):
        self.approve()
        data = json.loads(self.manifest.read_text(encoding="utf-8"))
        data["approval"]["approved_by"] = "someone-else"
        self.manifest.write_text(json.dumps(data), encoding="utf-8")
        self.assert_blocked(self.validate(), "approved_by must match")

    def test_missing_owner_allowlist_fails_closed(self):
        self.allowed_signers.unlink()
        self.assert_blocked(self.approve(), "--allowed-signers must point to the pinned owner allowlist")

    def test_approved_release_with_unchanged_file_passes(self):
        self.assertEqual(self.approve().returncode, 0)
        self.assertEqual(self.validate().returncode, 0)
        self.assertEqual([r["action"] for r in gate.read_audit(self.log)], ["approve", "validate"])

    def test_missing_file_is_blocked(self):
        self.file.unlink()
        self.assert_blocked(self.approve(), "cannot be read")

    def test_empty_file_is_blocked(self):
        self.file.write_bytes(b"")
        data = valid_manifest()
        data["assets"][0]["sha256"] = hashlib.sha256(b"").hexdigest()
        self.manifest.write_text(json.dumps(data), encoding="utf-8")
        self.assert_blocked(self.approve(), "file is empty")

    def test_file_replaced_after_approval_is_blocked(self):
        self.approve()
        other = self.dir / "other.mp4"
        other.write_bytes(b"a completely different video")
        other.replace(self.file)
        self.assert_blocked(self.validate(), "does not match sha256")

    def test_content_changed_with_same_size_is_blocked(self):
        self.approve()
        self.file.write_bytes(CONTENT[:-1] + b"X")
        self.assert_blocked(self.validate(), "does not match sha256")

    def test_new_hash_of_other_content_under_same_name_voids_the_approval(self):
        self.approve()
        new = b"another cut of the episode"
        self.file.write_bytes(new)
        data = json.loads(self.manifest.read_text(encoding="utf-8"))
        data["assets"][0].update(sha256=hashlib.sha256(new).hexdigest(), size_bytes=len(new))
        self.manifest.write_text(json.dumps(data), encoding="utf-8")
        self.assert_blocked(self.validate(), "approval digest does not match")

    def test_sha_mismatch_and_missing_sha_are_blocked(self):
        for value, text in (("0" * 64, "does not match sha256"), (None, "sha256 is required")):
            data = valid_manifest()
            data["assets"][0]["sha256"] = value
            self.manifest.write_text(json.dumps(data), encoding="utf-8")
            self.assert_blocked(self.approve(), text)

    def test_second_approval_is_refused(self):
        self.approve()
        self.assert_blocked(self.approve(), "only a release in AWAITING_OWNER_APPROVAL")
        self.assertEqual([r["result"] for r in gate.read_audit(self.log)], ["OK", "BLOCKED"])

    def test_damaged_or_missing_approval_record_is_blocked(self):
        self.approve()
        good = self.log.read_text(encoding="utf-8")
        for bad in (good.replace('"Vetal9001"', '"intruder"'), "not json\n"):
            self.log.write_text(bad, encoding="utf-8")
            self.assert_blocked(self.validate(), "BLOCKED")
        self.log.unlink()
        self.assert_blocked(self.validate(), "no matching approve record")

    def test_hand_written_approval_without_signature_is_blocked(self):
        data = valid_manifest()
        data["status"] = "APPROVED_FOR_MANUAL_PUBLISH"
        data["approval"] = {"approved": True, "approved_by": self.identity, "owner_identity": self.identity,
                            "approved_at": "now", "release_digest": gate.canonical_digest(data),
                            "target_platforms": ["youtube_shorts"]}
        self.manifest.write_text(json.dumps(data), encoding="utf-8")
        self.assert_blocked(self.validate(), "cryptographic owner signature")

    def test_symlink_and_path_escape_are_blocked(self):
        outside = self.dir / "outside.mp4"
        outside.write_bytes(CONTENT)
        self.file.unlink()
        self.file.symlink_to(outside)
        self.assert_blocked(self.approve(), "symlink")
        data = valid_manifest()
        data["assets"][0]["file"] = "../asset.mp4"
        self.manifest.write_text(json.dumps(data), encoding="utf-8")
        self.assert_blocked(self.approve(), "relative path")

    def test_unreadable_target_and_no_release_folder_fail_closed(self):
        self.file.unlink()
        self.file.mkdir()
        self.assert_blocked(self.approve(), "not a regular file")
        self.assertTrue(any("no release folder" in e for e in gate.validate_manifest(valid_manifest())))


class ApprovalTamperingTests(unittest.TestCase):
    """R5.1: replaying, replacing and rewriting approvals."""

    setUp = FileIntegrityTests.setUp
    run_gate = FileIntegrityTests.run_gate
    approve = FileIntegrityTests.approve
    validate = FileIntegrityTests.validate
    assert_blocked = FileIntegrityTests.assert_blocked

    def rewrite(self, **asset):
        data = valid_manifest()
        data["assets"][0].update(asset)
        self.manifest.write_text(json.dumps(data), encoding="utf-8")

    def test_approved_release_needs_the_expected_record(self):
        self.approve()
        self.assert_blocked(self.run_gate(), "--expect-record")
        self.assert_blocked(self.validate("0" * 64), "does not match the expected hash")
        self.assertEqual(self.validate().returncode, 0)

    def test_rewritten_manifest_and_log_cannot_forge_owner_signature(self):
        self.approve()
        kept = self.record
        evil = b"swapped video"
        self.file.write_bytes(evil)
        self.log.unlink()
        self.rewrite(sha256=hashlib.sha256(evil).hexdigest(), size_bytes=len(evil))
        attacker = self.dir / "attacker_ed25519"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(attacker)], check=True)
        forged = self.approve(key=attacker)
        self.assertEqual(forged.returncode, 1, forged.stdout + forged.stderr)
        self.assertIn("not signed by the pinned owner key", forged.stderr)
        after = json.loads(self.manifest.read_text(encoding="utf-8"))
        self.assertEqual(after["status"], "AWAITING_OWNER_APPROVAL")
        self.assertNotIn("approval", after)

    def test_a_different_private_key_cannot_impersonate_the_owner(self):
        attacker = self.dir / "attacker_ed25519"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(attacker)], check=True)
        result = self.approve(key=attacker)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("not signed by the pinned owner key", result.stderr)

    def test_superseded_approval_cannot_be_replayed(self):
        self.approve()
        old_manifest, old_record = self.manifest.read_text(encoding="utf-8"), self.record
        data = valid_manifest()
        data["assets"][0]["caption"] = "corrected caption"
        self.manifest.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(self.approve().returncode, 0)
        self.manifest.write_text(old_manifest, encoding="utf-8")
        self.assert_blocked(self.validate(old_record), "latest approval")

    def test_record_of_another_release_cannot_be_reused(self):
        self.approve()
        data = json.loads(self.manifest.read_text(encoding="utf-8"))
        data["release_id"] = "DT-PILOT-002"
        data["approval"]["release_digest"] = gate.canonical_digest(data)
        self.manifest.write_text(json.dumps(data), encoding="utf-8")
        self.assert_blocked(self.validate(), "no matching approve record")

    def test_manifest_edited_with_recomputed_hashes_is_blocked(self):
        self.approve()
        new = b"another cut"
        self.file.write_bytes(new)
        data = json.loads(self.manifest.read_text(encoding="utf-8"))
        data["assets"][0].update(sha256=hashlib.sha256(new).hexdigest(), size_bytes=len(new))
        data["approval"]["release_digest"] = gate.canonical_digest(data)
        self.manifest.write_text(json.dumps(data), encoding="utf-8")
        self.assert_blocked(self.validate(), "latest approval")

    def test_log_truncated_or_reordered_is_blocked(self):
        self.approve()
        self.validate()
        lines = self.log.read_text(encoding="utf-8").splitlines(True)
        for bad in ("".join(reversed(lines)), "".join(lines[1:])):
            self.log.write_text(bad, encoding="utf-8")
            self.assert_blocked(self.validate(), "BLOCKED")


if __name__ == "__main__":
    unittest.main()
