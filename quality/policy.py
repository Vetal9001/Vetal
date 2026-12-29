#!/usr/bin/env python3
"""Status and release-gate policy for the FOX quality suite (FQ-01, FQ-07).

Check statuses: PASS, FAIL, EXPECTED_DEFECT (a failing check that reproduces a registered open finding), NOT_RUN.
The gate is decided only from structured fields, never from a check's name. Anything missing, malformed or unknown blocks.

A change cannot lift its own block:
  * a finding counts as closed only if the register of the BASE branch already says so (and the change does not reopen it);
  * severity is the strictest of this register, the base register and the floor written below;
  * findings and checks listed below must be present.

  python3 quality/policy.py --register REG --base-register BASE_REG --results results.json --expect-sha SHA
  python3 quality/policy.py --register REG --base-register BASE_REG --register-only
Without --base-register nothing counts as closed. Exit 0 = gate OPEN, 1 = BLOCKED.
"""
import argparse, json, sys

STATUSES = ("PASS", "FAIL", "EXPECTED_DEFECT", "NOT_RUN")
SEVERITIES = ("P0", "P1", "P2", "P3")
STATES = ("CLOSED_VERIFIED", "FIXED_NOT_VERIFIED", "OPEN", "BLOCKED_OWNER_APPROVAL", "NOT_APPLICABLE")
CLOSED_STATES = ("CLOSED_VERIFIED", "NOT_APPLICABLE")
NON_BLOCKING_SEVERITIES = ("P2", "P3")

# Findings that may never disappear from a register or be rated below this severity.
SEVERITY_FLOOR = {"FQ-01": "P1", "FQ-07": "P1", "QB-01": "P1", "QB-02": "P1", "QB-03": "P1", "QB-04": "P1", "QB-05": "P1"}

# Checks that must have run. Removing one from the suite blocks the gate.
REQUIRED_CHECKS = (
    "noct-desk/unit+regression(emulated)", "noct-desk/quality-policy", "noct-desk/gate-mutations", "noct-desk/budget-monitor",
    "noct-desk/workerd+localD1 e2e+540", "noct-desk/baseline comparison b6a0cca", "noct-desk-deployed/own-tests(emulated)",
    "distribution-gate/tests", "distribution-gate/probe", "distribution-gate-fix/tests", "distribution-gate-fix/probe",
    "repository/secret pattern scan",
)


class RegisterError(ValueError):
    pass


def blocking_severity(severity):
    return severity not in NON_BLOCKING_SEVERITIES


def strictest(*severities):
    found = [s for s in severities if s is not None]
    if not found or any(s not in SEVERITIES for s in found):
        return None  # unknown -> blocks
    return min(found, key=SEVERITIES.index)


def classify(passed, defect, findings):
    """Status of a check that ran. A failure is EXPECTED only if it names a registered finding that is still open."""
    if passed:
        return "PASS"
    f = findings.get(defect) if defect else None
    return "EXPECTED_DEFECT" if f and f.get("final_state") not in CLOSED_STATES else "FAIL"


def parse_register(data):
    if not isinstance(data, dict) or not isinstance(data.get("findings"), list) or not data["findings"]:
        raise RegisterError("register must hold a non-empty 'findings' list")
    out = {}
    for f in data["findings"]:
        if not isinstance(f, dict) or not isinstance(f.get("id"), str) or not f["id"].strip():
            raise RegisterError("finding without an id")
        if f["id"] in out:
            raise RegisterError(f"duplicate finding {f['id']}")
        if f.get("severity") not in SEVERITIES:
            raise RegisterError(f"{f['id']}: unknown severity {f.get('severity')!r}")
        if f.get("final_state") not in STATES:
            raise RegisterError(f"{f['id']}: unknown state {f.get('final_state')!r}")
        v = f.get("verification")
        if f["final_state"] == "CLOSED_VERIFIED" and not (isinstance(v, dict) and all(str(v.get(k) or "").strip() for k in ("by", "evidence"))):
            raise RegisterError(f"{f['id']}: CLOSED_VERIFIED needs verification.by and verification.evidence")
        out[f["id"]] = f
    return out


def _no_duplicate_keys(pairs):
    keys = [k for k, _ in pairs]
    if len(keys) != len(set(keys)):
        raise RegisterError("duplicate key in JSON")
    return dict(pairs)


def load_findings(path):
    with open(path, encoding="utf-8") as fh:
        return parse_register(json.load(fh, object_pairs_hook=_no_duplicate_keys))


def effective_findings(head, base):
    """Merge this change's register with the base branch's one; the stricter value always wins."""
    out = {}
    for fid in set(head) | set(base or {}):
        h, b = head.get(fid), (base or {}).get(fid)
        severity = strictest(*(x["severity"] for x in (h, b) if x), SEVERITY_FLOOR.get(fid))
        closed = bool(h and b and h["final_state"] in CLOSED_STATES and b["final_state"] in CLOSED_STATES)
        if closed:
            state = h["final_state"]
        elif h is None:
            state = "removed by this change"
        elif h["final_state"] in CLOSED_STATES:
            state = f"{h['final_state']} claimed by this change, not confirmed by the base branch"
        else:
            state = h["final_state"]
        out[fid] = dict(id=fid, severity=severity, final_state=h["final_state"] if closed else state, closed=closed)
    return out


def finding_blockers(head, base):
    out = [f"required finding {fid} is missing from the register" for fid in SEVERITY_FLOOR if fid not in head]
    for fid, f in sorted(effective_findings(head, base).items()):
        if not f["closed"] and blocking_severity(f["severity"]):
            out.append(f"open finding {fid} ({f['severity']}, {f['final_state']})")
    return out


def suite_failures(results):
    """What makes the test job red: unexpected failures and required checks that did not run."""
    out = [f"FAIL {r['id']}" for r in results if r["status"] == "FAIL"]
    out += [f"required check NOT_RUN: {r['id']}" for r in results if r["status"] == "NOT_RUN" and r.get("required", True)]
    out += [f"unknown status {r['status']!r}: {r['id']}" for r in results if r["status"] not in STATUSES]
    if not any(r["status"] == "PASS" for r in results):
        out.append("no check passed")
    return out


def check_blockers(results, head, base):
    findings = effective_findings(head, base)
    out = suite_failures(results)
    ran = {r["id"] for r in results if r["status"] in ("PASS", "EXPECTED_DEFECT")}
    out += [f"required check absent or not run: {c}" for c in REQUIRED_CHECKS if c not in ran]
    for r in results:
        if r["status"] == "EXPECTED_DEFECT":
            f = findings.get(r.get("defect"))
            if not f or blocking_severity(f["severity"]):
                out.append(f"EXPECTED_DEFECT {r['id']} ({r.get('defect')}, {f['severity'] if f else 'unregistered'})")
    return out


def evaluate(register, base_register=None, results_path=None, expect_sha=None, register_only=False):
    """Returns the list of blockers; empty = OPEN. Any error is itself a blocker."""
    try:
        head = load_findings(register)
        base = load_findings(base_register) if base_register else None
        out = finding_blockers(head, base)
        if base is None:
            out.append("no base-branch register: closures cannot be confirmed independently")
        if not register_only:
            with open(results_path, encoding="utf-8") as fh:
                data = json.load(fh)
            if not expect_sha or data["meta"]["head_sha"] != expect_sha:
                out.append("results do not belong to the commit under test")
            out += check_blockers(data["results"], head, base)
        return out
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        return [f"cannot evaluate: {type(e).__name__}: {e}"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--register", required=True)
    ap.add_argument("--base-register")
    ap.add_argument("--results")
    ap.add_argument("--expect-sha")
    ap.add_argument("--register-only", action="store_true")
    a = ap.parse_args(argv)
    blockers = evaluate(a.register, a.base_register, a.results, a.expect_sha, a.register_only)
    print("RELEASE GATE: " + ("BLOCKED" if blockers else "OPEN"))
    for b in blockers:
        print(" -", b)
    return 1 if blockers else 0


if __name__ == "__main__":
    sys.exit(main())
