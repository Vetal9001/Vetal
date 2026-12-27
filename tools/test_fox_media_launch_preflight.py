import csv
import tempfile
import unittest
from pathlib import Path

from tools.fox_media_launch_preflight import build_report, inspect_registry, _score


class LaunchPreflightTests(unittest.TestCase):
    def make_repo(self, *, export=False, score="88", approval="approved", qc="PASS"):
        temp = tempfile.TemporaryDirectory()
        root = Path(temp.name)
        (root / "fox-media-pipeline/scripts").mkdir(parents=True)
        (root / "fox-media-pipeline/pipeline").mkdir(parents=True)
        (root / "fox-media-pipeline/scripts/FM-001.json").write_text("{}", encoding="utf-8")
        if export:
            target = root / "fox-media/videos/FM-001.mp4"
            target.parent.mkdir(parents=True)
            target.write_bytes(b"test placeholder")
        registry = root / "fox-media-pipeline/registry.csv"
        with registry.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=[
                "id", "title", "content_score", "chatgpt_audit", "tech_qc", "owner_approval", "file"
            ])
            writer.writeheader()
            writer.writerow({
                "id": "FM-001", "title": "Test", "content_score": score,
                "chatgpt_audit": "", "tech_qc": qc, "owner_approval": approval,
                "file": "fox-media/videos/FM-001.mp4",
            })
        return temp, root

    def test_missing_export_blocks_release(self):
        temp, root = self.make_repo(export=False)
        self.addCleanup(temp.cleanup)
        result = inspect_registry(root)
        self.assertEqual(result["status"], "BLOCKED")
        self.assertIn("export_exists", result["items"][0]["failed_gates"])

    def test_score_below_threshold_blocks_release(self):
        temp, root = self.make_repo(export=True, score="82")
        self.addCleanup(temp.cleanup)
        result = inspect_registry(root)
        self.assertIn("editorial_score_at_least_85", result["items"][0]["failed_gates"])

    def test_missing_owner_approval_blocks_release(self):
        temp, root = self.make_repo(export=True, approval="pending")
        self.addCleanup(temp.cleanup)
        result = inspect_registry(root)
        self.assertIn("owner_approval_recorded", result["items"][0]["failed_gates"])

    def test_technical_qc_failure_blocks_release(self):
        temp, root = self.make_repo(export=True, qc="FAIL")
        self.addCleanup(temp.cleanup)
        result = inspect_registry(root)
        self.assertIn("technical_qc_pass", result["items"][0]["failed_gates"])

    def test_all_registry_gates_pass_only_when_all_evidence_exists(self):
        temp, root = self.make_repo(export=True)
        self.addCleanup(temp.cleanup)
        result = inspect_registry(root)
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["items"][0]["status"], "ELIGIBLE_FOR_OWNER_REVIEW")

    def test_production_registry_columns_keep_scores_and_approval_in_correct_fields(self):
        registry = Path(__file__).resolve().parents[1] / "fox-media-pipeline" / "registry.csv"
        with registry.open(newline="", encoding="utf-8-sig") as handle:
            rows = {row["id"]: row for row in csv.DictReader(handle)}
        self.assertEqual(_score(rows["FM-001"]), 85.0)
        self.assertEqual(rows["FM-001"]["tech_qc"], "NOT_RENDERED")
        self.assertEqual(rows["FM-001"]["owner_approval"], "PENDING_EXACT_CANDIDATE_FILE")
        self.assertEqual(_score(rows["FM-003"]), 86.0)
        self.assertEqual(rows["FM-003"]["tech_qc"], "NOT_RENDERED")
        self.assertEqual(rows["FM-003"]["owner_approval"], "PENDING_EXACT_CANDIDATE_FILE")

    def test_revision_score_parser_does_not_confuse_script_version_with_score(self):
        self.assertEqual(_score({"content_score": "not self-scored", "chatgpt_audit": "pending (v3 REVISION 82)"}), 82.0)

    def test_missing_environment_never_reports_launch_ready(self):
        temp, root = self.make_repo(export=False)
        self.addCleanup(temp.cleanup)
        result = build_report(root)
        self.assertEqual(result["status"], "BLOCKED")
        self.assertEqual(result["side_effects"], "NONE")


if __name__ == "__main__":
    unittest.main()
