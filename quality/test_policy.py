import json, pathlib, subprocess, sys, tempfile, unittest

import policy

HERE = pathlib.Path(__file__).resolve().parent


def check(status, id="c", defect=None, required=True):
    return dict(id=id, status=status, defect=defect, required=required)


def finding(id="QB-X", severity="P1", state="OPEN"):
    return {id: dict(id=id, severity=severity, final_state=state)}


class PolicyTests(unittest.TestCase):
    def run_gate(self, results, findings):
        with tempfile.TemporaryDirectory() as d:
            r, f = pathlib.Path(d) / "r.json", pathlib.Path(d) / "f.json"
            r.write_text(json.dumps({"results": results}))
            f.write_text(json.dumps({"findings": list(findings.values())}))
            return subprocess.run([sys.executable, str(HERE / "policy.py"), str(r), str(f)], capture_output=True, text=True)

    def test_probe_that_finds_a_p1_defect_blocks_the_release(self):
        findings = finding()
        status = policy.classify(False, "QB-X", findings)
        self.assertEqual(status, "EXPECTED_DEFECT")
        p = self.run_gate([check("PASS"), check(status, "probe", "QB-X")], findings)
        self.assertEqual(p.returncode, 1)
        self.assertIn("BLOCKED", p.stdout)

    def test_clean_results_and_closed_findings_open_the_gate(self):
        p = self.run_gate([check("PASS")], finding(state="CLOSED_VERIFIED"))
        self.assertEqual(p.returncode, 0, p.stdout)

    def test_unregistered_or_closed_finding_failure_is_a_plain_fail(self):
        self.assertEqual(policy.classify(False, None, finding()), "FAIL")
        self.assertEqual(policy.classify(False, "OTHER", finding()), "FAIL")
        self.assertEqual(policy.classify(False, "QB-X", finding(state="CLOSED_VERIFIED")), "FAIL")

    def test_a_name_cannot_unblock_a_failure(self):
        for name in ("PROBE missing file", "probe", "expected", "noct-desk/unit"):
            self.assertTrue(policy.gate_blockers([check("PASS"), check("FAIL", name)], {}), name)

    def test_fixed_but_not_verified_or_waiting_for_owner_still_blocks(self):
        for state in ("OPEN", "FIXED_NOT_VERIFIED", "BLOCKED_OWNER_APPROVAL", "CLOSED", ""):
            self.assertTrue(policy.gate_blockers([check("PASS")], finding(state=state)), state)

    def test_unknown_severity_blocks_and_p2_does_not(self):
        self.assertTrue(policy.gate_blockers([check("PASS")], finding(severity=None)))
        self.assertEqual(policy.gate_blockers([check("PASS")], finding(severity="P2")), [])

    def test_not_run_is_never_a_pass(self):
        self.assertTrue(policy.suite_failures([check("PASS"), check("NOT_RUN")]))
        self.assertEqual(policy.suite_failures([check("PASS"), check("NOT_RUN", required=False)]), [])
        self.assertTrue(policy.suite_failures([check("NOT_RUN", required=False)]))
        self.assertTrue(policy.suite_failures([]))

    def test_unreadable_input_is_blocked(self):
        p = subprocess.run([sys.executable, str(HERE / "policy.py"), "/nonexistent", "/nonexistent"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 1)
        self.assertIn("BLOCKED", p.stdout)


if __name__ == "__main__":
    unittest.main()
