"""Policy and bypass tests (FQ-01, FQ-07). Every test tries to get an OPEN gate that must not be given."""
import copy, json, pathlib, subprocess, sys, tempfile, unittest

import policy

HERE = pathlib.Path(__file__).resolve().parent
SHA = "a" * 40


def finding(fid, severity="P1", state="CLOSED_VERIFIED", **kw):
    f = dict(id=fid, severity=severity, final_state=state, **kw)
    if state == "CLOSED_VERIFIED":
        f.setdefault("verification", dict(by="auditor", evidence="report"))
    return f


def register(**overrides):
    """All required findings closed. overrides: id -> finding dict, or None to drop it."""
    items = {fid: finding(fid, sev) for fid, sev in policy.SEVERITY_FLOOR.items()}
    items.update(overrides)
    return {"findings": [f for f in items.values() if f is not None]}


def checks(**changes):
    out = [dict(id=c, status="PASS", required=True, defect=None) for c in policy.REQUIRED_CHECKS]
    for r in out:
        r.update(changes.get(r["id"], {}))
    return out


class Base(unittest.TestCase):
    def gate(self, head, base, results=None, expect=SHA, sha=SHA, register_only=False, raw_head=None):
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            (d / "h.json").write_text(raw_head if raw_head is not None else json.dumps(head))
            args = ["--register", str(d / "h.json")]
            if base is not None:
                (d / "b.json").write_text(json.dumps(base))
                args += ["--base-register", str(d / "b.json")]
            if register_only:
                args.append("--register-only")
            else:
                (d / "r.json").write_text(json.dumps({"meta": {"head_sha": sha}, "results": checks() if results is None else results}))
                args += ["--results", str(d / "r.json"), "--expect-sha", expect]
            p = subprocess.run([sys.executable, str(HERE / "policy.py"), *args], capture_output=True, text=True)
        return p.returncode, p.stdout

    def blocked(self, *a, why=None, **kw):
        rc, out = self.gate(*a, **kw)
        self.assertEqual(rc, 1, out)
        self.assertIn("BLOCKED", out)
        if why:
            self.assertIn(why, out)


class GateTests(Base):
    def test_everything_closed_in_both_registers_opens(self):
        rc, out = self.gate(register(), register())
        self.assertEqual(rc, 0, out)

    def test_open_p0_and_p1_block(self):
        for sev in ("P0", "P1"):
            r = register(**{"QB-09": finding("QB-09", sev, "OPEN")})
            self.blocked(r, r, why="QB-09")

    def test_open_p2_does_not_block(self):
        r = register(**{"NF-9": finding("NF-9", "P2", "OPEN")})
        self.assertEqual(self.gate(r, r)[0], 0)

    def test_fixed_not_verified_is_not_closed(self):
        for state in ("FIXED_NOT_VERIFIED", "BLOCKED_OWNER_APPROVAL", "OPEN"):
            r = register(**{"QB-03": finding("QB-03", "P1", state)})
            self.blocked(r, r, why="QB-03")

    def test_change_cannot_close_its_own_block(self):
        base = register(**{"QB-01": finding("QB-01", "P1", "OPEN")})
        self.blocked(register(), base, why="not confirmed by the base branch")

    def test_change_cannot_downgrade_p1_to_p2(self):
        base = register(**{"QB-09": finding("QB-09", "P1", "OPEN")})
        head = register(**{"QB-09": finding("QB-09", "P2", "OPEN")})
        self.blocked(head, base, why="QB-09 (P1")

    def test_downgrade_below_the_floor_blocks_even_if_the_base_was_downgraded_too(self):
        r = register(**{"QB-01": finding("QB-01", "P3", "OPEN")})
        self.blocked(r, r, why="QB-01 (P1")

    def test_change_cannot_delete_a_finding(self):
        base = register(**{"QB-09": finding("QB-09", "P1", "OPEN")})
        self.blocked(register(), base, why="QB-09")
        self.blocked(register(**{"QB-04": None}), register(), why="required finding QB-04 is missing")

    def test_not_applicable_is_also_a_closure_and_needs_the_base(self):
        base = register(**{"QB-02": finding("QB-02", "P1", "OPEN")})
        self.blocked(register(**{"QB-02": finding("QB-02", "P1", "NOT_APPLICABLE")}), base)

    def test_without_a_base_register_the_gate_stays_blocked(self):
        self.blocked(register(), None, why="cannot be confirmed independently")

    def test_register_only_mode_enforces_the_same_rules(self):
        self.assertEqual(self.gate(register(), register(), register_only=True)[0], 0)
        self.blocked(register(), register(**{"QB-01": finding("QB-01", "P1", "OPEN")}), register_only=True)

    def test_missing_or_malformed_register_blocks(self):
        good = register()
        for raw in ("", "not json", "[]", "{}", '{"findings": []}', '{"findings": [1]}', '{"findings": [], "findings": []}'):
            self.blocked(None, good, raw_head=raw, why="cannot evaluate")
        for bad in (dict(severity="p1"), dict(severity=None), dict(final_state="CLOSED"), dict(id="")):
            r = copy.deepcopy(good)
            r["findings"][0].update(bad)
            self.blocked(r, good, why="cannot evaluate")
        twice = copy.deepcopy(good)
        twice["findings"].append(twice["findings"][0])
        self.blocked(twice, good, why="duplicate finding")
        rc, out = policy.main(["--register", "/nonexistent", "--register-only"]), ""
        self.assertEqual(rc, 1)

    def test_duplicate_json_key_cannot_hide_a_severity(self):
        raw = json.dumps(register()).replace('"severity": "P1"', '"severity": "P1", "severity": "P2"', 1)
        self.blocked(None, register(), raw_head=raw, why="duplicate key")

    def test_closed_verified_without_verifier_blocks(self):
        r = register()
        del r["findings"][0]["verification"]
        self.blocked(r, register(), why="needs verification")

    def test_expected_defect_is_not_a_pass(self):
        head = register(**{"QB-03": finding("QB-03", "P1", "OPEN")})
        self.assertEqual(policy.classify(False, "QB-03", policy.parse_register(head)), "EXPECTED_DEFECT")
        res = checks(**{"distribution-gate/probe": dict(status="EXPECTED_DEFECT", defect="QB-03")})
        self.blocked(head, head, res, why="EXPECTED_DEFECT distribution-gate/probe")

    def test_unregistered_or_closed_finding_failure_is_a_plain_fail(self):
        closed = policy.parse_register(register())
        self.assertEqual(policy.classify(False, None, closed), "FAIL")
        self.assertEqual(policy.classify(False, "OTHER", closed), "FAIL")
        self.assertEqual(policy.classify(False, "QB-03", closed), "FAIL")

    def test_a_name_cannot_unblock_a_failure(self):
        for name in ("PROBE missing file", "probe", "expected"):
            self.blocked(register(), register(), checks() + [dict(id=name, status="FAIL")], why="FAIL")

    def test_removing_or_skipping_a_required_check_blocks(self):
        for check in policy.REQUIRED_CHECKS:
            self.blocked(register(), register(), [r for r in checks() if r["id"] != check], why=check)
        res = checks(**{"distribution-gate/probe": dict(status="NOT_RUN", required=False)})
        self.blocked(register(), register(), res, why="distribution-gate/probe")

    def test_results_of_another_commit_block(self):
        self.blocked(register(), register(), sha="b" * 40, why="do not belong")
        self.blocked(register(), register(), expect="", why="do not belong")

    def test_empty_results_block(self):
        self.blocked(register(), register(), [], why="no check passed")


if __name__ == "__main__":
    unittest.main()
