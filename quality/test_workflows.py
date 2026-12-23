"""FQ-07: static checks of gate workflows. Behavioral API checks live in test_base_gate.py."""
import pathlib, re, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
WF = ROOT / ".github/workflows"


def code(name):
    return "\n".join(line for line in (WF / name).read_text().splitlines() if not line.lstrip().startswith("#"))


class WorkflowTests(unittest.TestCase):
    def test_no_workflow_of_this_branch_has_a_paths_filter(self):
        files = sorted(WF.glob("*.yml"))
        self.assertTrue(files)
        for f in files:
            self.assertIsNone(re.search(r"\bpaths(-ignore)?\s*:", code(f.name)), f.name)

    def test_gate_runs_on_every_pull_request(self):
        text = code("fox-quality.yml")
        self.assertRegex(text, r"(?m)^  pull_request:\s*$")
        self.assertNotRegex(text, r"(?m)^    (branches|branches-ignore|types):\s*\[?[^\]\n]*\]?\s*\n(?=  push)")

    def test_gate_job_cannot_be_skipped_or_ignored(self):
        job = code("fox-quality.yml").split("release-gate:")[1]
        self.assertIn("needs: tests", job)
        self.assertRegex(job, r"(?m)^    if: always\(\)\s*$")
        for f in ("fox-quality.yml", "release-gate-base.yml"):
            self.assertNotIn("continue-on-error", code(f))
        self.assertIn('bash quality/run_gate.sh /tmp/fq-out/results.json "$BASE_SHA" "$HEAD_SHA"', job)
        self.assertNotIn("|| true", job)

    def test_default_branch_gate_never_runs_pull_request_code(self):
        text = code("release-gate-base.yml")
        self.assertIn("pull_request_target", text)
        self.assertNotRegex(text, r"ref:\s*.*head")
        self.assertNotRegex(text, r"\b(npm|node|bash|sh|pip)\s")
        self.assertEqual(re.findall(r"python3\s+(\S+)", text),
                         ["quality/base_gate.py", "quality/base_gate.py", "quality/policy.py"])
        self.assertNotRegex(text, r"write")

    def test_default_branch_gate_protects_trusted_tests_and_checks_exact_head(self):
        text = code("release-gate-base.yml")
        self.assertIn("actions: read", text)
        self.assertIn("persist-credentials: false", text)
        self.assertIn("python3 quality/base_gate.py --check-paths /tmp/changed-files.txt", text)
        self.assertIn("python3 quality/base_gate.py --verify-tests --head-sha", text)
        self.assertIn("python3 quality/policy.py --register /tmp/head.json --base-register", text)
        self.assertIn("HEAD_REPO:", text)
        self.assertNotIn("--depth=1", text)
        self.assertNotIn("permissions:\n  contents: write", text)
        self.assertNotIn("GITHUB_TOKEN", text.split("      - name: Verify the exact PR head passed")[0])


class GateScriptTests(unittest.TestCase):
    """run_gate.sh in a throw-away repository: the base branch's register and policy are really used."""

    def run_case(self, base_state, head_state, base_has_gate=True):
        import json, shutil, subprocess, sys, tempfile
        sys.path.insert(0, str(ROOT / "quality"))
        import policy
        import test_policy as t
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            git = lambda *a: subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *a], cwd=d, check=True, capture_output=True, text=True).stdout.strip()
            git("init", "-q")
            reg = d / "audit/FOX-MASTER-QUALITY-001/R5.1/FINDINGS_REGISTER.json"

            def write(state):
                reg.parent.mkdir(parents=True, exist_ok=True)
                reg.write_text(json.dumps(t.register(**{"QB-01": t.finding("QB-01", "P1", state)})))
                (d / "quality").mkdir(exist_ok=True)
                shutil.copy(ROOT / "quality/policy.py", d / "quality/policy.py")

            if base_has_gate:
                write(base_state)
            else:
                (d / "x").write_text("x")
            git("add", "-A"); git("commit", "-qm", "base"); base = git("rev-parse", "HEAD")
            write(head_state)
            git("add", "-A"); git("commit", "-qm", "head", "--allow-empty"); head = git("rev-parse", "HEAD")
            (d / "results.json").write_text(json.dumps({"meta": {"head_sha": head}, "results": t.checks()}))
            p = subprocess.run(["bash", str(ROOT / "quality/run_gate.sh"), "results.json", base, head], cwd=d, capture_output=True, text=True)
            return p.returncode, p.stdout

    def test_closed_in_base_and_head_opens(self):
        rc, out = self.run_case("CLOSED_VERIFIED", "CLOSED_VERIFIED")
        self.assertEqual(rc, 0, out)

    def test_head_closing_an_open_base_finding_stays_blocked(self):
        rc, out = self.run_case("OPEN", "CLOSED_VERIFIED")
        self.assertEqual(rc, 1, out)

    def test_base_without_a_gate_stays_blocked(self):
        rc, out = self.run_case("OPEN", "CLOSED_VERIFIED", base_has_gate=False)
        self.assertEqual(rc, 1, out)
        self.assertIn("no gate to confirm against", out)


if __name__ == "__main__":
    unittest.main()
