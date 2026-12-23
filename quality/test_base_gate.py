"""Unit tests for the trusted default-branch release gate."""
import pathlib
import tempfile
import unittest

import base_gate


SHA = "a" * 40


def run(run_id=123, sha=SHA, event="pull_request", path=".github/workflows/fox-quality.yml", status="completed", created="2026-12-23T00:00:00Z", attempt=1):
    return {"id": run_id, "head_sha": sha, "event": event, "path": path, "status": status, "created_at": created, "run_attempt": attempt}


def jobs(conclusion="success", status="completed", name=base_gate.TEST_JOB_NAME):
    return {"jobs": [{"id": 9, "name": name, "status": status, "conclusion": conclusion}]}


class ProtectedPathTests(unittest.TestCase):
    def test_trusted_gate_and_test_files_are_protected(self):
        for path in (
            ".github/workflows/fox-quality.yml",
            ".github/workflows/release-gate-base.yml",
            ".github/CODEOWNERS",
            "quality/policy.py",
            "quality/run_quality.py",
            "quality/test_policy.py",
            "noct-desk/test/harness.js",
            "noct-desk/test-d1/counter.test.js",
            "noct-desk/test-local/run_local.py",
            "noct-desk/package.json",
            "noct-desk/package-lock.json",
            "noct-desk/wrangler.toml",
            "noct-desk/tools/test_d1_budget_monitor.py",
        ):
            with self.subTest(path=path):
                self.assertTrue(base_gate.is_protected_path(path))

    def test_application_changes_remain_testable(self):
        for path in (
            "noct-desk/src/desk.js",
            "noct-desk/src/publish.js",
            "noct-desk/migrations/0004.sql",
            "README.md",
        ):
            with self.subTest(path=path):
                self.assertFalse(base_gate.is_protected_path(path))

    def test_check_paths_file_blocks_trusted_file_changes(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "changed.txt"
            p.write_text("noct-desk/src/desk.js\nquality/policy.py\n", encoding="utf-8")
            with self.assertRaisesRegex(base_gate.GateError, "quality/policy.py"):
                base_gate.check_paths_file(str(p))

    def test_check_paths_file_allows_application_only_changes(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "changed.txt"
            p.write_text("noct-desk/src/desk.js\n", encoding="utf-8")
            self.assertEqual(base_gate.check_paths_file(str(p)), ["noct-desk/src/desk.js"])

    def test_protected_changes_are_sorted_and_unique(self):
        self.assertEqual(
            base_gate.protected_changes(["quality/policy.py", "quality/policy.py", "noct-desk/src/desk.js"]),
            ["quality/policy.py"],
        )


class TrustedTestRunTests(unittest.TestCase):
    def test_exact_sha_test_job_success_passes_even_if_release_gate_job_makes_workflow_red(self):
        result = base_gate.verify_test_job(
            {"workflow_runs": [run()]},
            SHA,
            lambda run_id: jobs("success"),
        )
        self.assertEqual(result["conclusion"], "success")
        self.assertEqual(result["head_sha"], SHA)

    def test_wrong_sha_is_rejected(self):
        with self.assertRaisesRegex(base_gate.GateError, "exact head SHA"):
            base_gate.verify_test_job({"workflow_runs": [run(sha="b" * 40)]}, SHA, lambda _: jobs())

    def test_wrong_event_is_rejected(self):
        with self.assertRaisesRegex(base_gate.GateError, "exact head SHA"):
            base_gate.verify_test_job({"workflow_runs": [run(event="push")]}, SHA, lambda _: jobs())

    def test_wrong_workflow_path_is_rejected(self):
        with self.assertRaisesRegex(base_gate.GateError, "exact head SHA"):
            base_gate.verify_test_job({"workflow_runs": [run(path=".github/workflows/other.yml")]}, SHA, lambda _: jobs())

    def test_missing_run_is_rejected(self):
        with self.assertRaisesRegex(base_gate.GateError, "exact head SHA"):
            base_gate.verify_test_job({"workflow_runs": []}, SHA, lambda _: jobs())

    def test_incomplete_run_is_rejected(self):
        with self.assertRaisesRegex(base_gate.GateError, "not completed"):
            base_gate.verify_test_job({"workflow_runs": [run(status="in_progress")]}, SHA, lambda _: jobs())

    def test_missing_or_duplicate_test_job_is_rejected(self):
        with self.assertRaisesRegex(base_gate.GateError, "found 0"):
            base_gate.verify_test_job({"workflow_runs": [run()]}, SHA, lambda _: {"jobs": []})
        with self.assertRaisesRegex(base_gate.GateError, "found 2"):
            base_gate.verify_test_job({"workflow_runs": [run()]}, SHA, lambda _: {"jobs": [jobs()["jobs"][0], jobs()["jobs"][0]]})

    def test_failed_or_skipped_test_job_is_rejected(self):
        for status, conclusion in (("completed", "failure"), ("completed", "cancelled"), ("completed", "skipped"), ("in_progress", None)):
            with self.subTest(status=status, conclusion=conclusion):
                with self.assertRaises(base_gate.GateError):
                    base_gate.verify_test_job({"workflow_runs": [run()]}, SHA, lambda _, s=status, c=conclusion: jobs(c, s))

    def test_latest_rerun_wins_not_an_older_success(self):
        old = run(run_id=1, created="2026-12-22T23:00:00Z")
        latest = run(run_id=2, created="2026-12-23T00:00:00Z", attempt=2)
        with self.assertRaisesRegex(base_gate.GateError, "did not succeed"):
            base_gate.verify_test_job(
                {"workflow_runs": [old, latest]},
                SHA,
                lambda run_id: jobs("success" if run_id == 1 else "failure"),
            )


if __name__ == "__main__":
    unittest.main()
