#!/usr/bin/env python3
"""Status and release-gate policy for the FOX quality suite (FQ-01).

Check statuses:  PASS, FAIL, EXPECTED_DEFECT (a failing check that reproduces a registered open finding), NOT_RUN.
The release gate is decided only from structured fields (status, severity, required, finding status), never from a
check's name. Anything unknown is treated as blocking.

  python3 quality/policy.py results.json FINDINGS_REGISTER.json      # exit 0 = gate OPEN, 1 = BLOCKED
"""
import json, sys

STATUSES = ("PASS", "FAIL", "EXPECTED_DEFECT", "NOT_RUN")
CLOSED_STATES = ("CLOSED_VERIFIED", "NOT_APPLICABLE")
NON_BLOCKING_SEVERITIES = ("P2", "P3")


def blocking_severity(severity):
    return severity not in NON_BLOCKING_SEVERITIES  # P0, P1, missing or unknown block


def classify(passed, defect, findings):
    """Status of a check that ran. A failure is EXPECTED only if it names a registered finding that is still open."""
    if passed:
        return "PASS"
    f = findings.get(defect) if defect else None
    return "EXPECTED_DEFECT" if f and f.get("final_state") not in CLOSED_STATES else "FAIL"


def suite_failures(results):
    """What makes the test job red: unexpected failures and required checks that did not run."""
    out = [f"FAIL {r['id']}" for r in results if r["status"] == "FAIL"]
    out += [f"required check NOT_RUN: {r['id']}" for r in results if r["status"] == "NOT_RUN" and r.get("required", True)]
    out += [f"unknown status {r['status']!r}: {r['id']}" for r in results if r["status"] not in STATUSES]
    if not any(r["status"] == "PASS" for r in results):
        out.append("no check passed")
    return out


def gate_blockers(results, findings):
    """Reasons why a release is BLOCKED. Empty list = gate OPEN."""
    out = suite_failures(results)
    for r in results:
        if r["status"] == "EXPECTED_DEFECT":
            f = findings.get(r.get("defect"), {})
            if blocking_severity(f.get("severity")):
                out.append(f"EXPECTED_DEFECT {r['id']} ({r.get('defect')}, {f.get('severity')})")
    for fid, f in sorted(findings.items()):
        if f.get("final_state") not in CLOSED_STATES and blocking_severity(f.get("severity")):
            out.append(f"open finding {fid} ({f.get('severity')}, {f.get('final_state')})")
    return out


def load_findings(path):
    data = json.load(open(path, encoding="utf-8"))
    return {f["id"]: f for f in data["findings"]}


def main(argv):
    try:
        results = json.load(open(argv[1], encoding="utf-8"))["results"]
        findings = load_findings(argv[2])
        blockers = gate_blockers(results, findings)
    except (OSError, ValueError, KeyError, IndexError, TypeError) as e:
        print(f"RELEASE GATE: BLOCKED (cannot evaluate: {type(e).__name__}: {e})")
        return 1
    print("RELEASE GATE: " + ("BLOCKED" if blockers else "OPEN"))
    for b in blockers:
        print(" -", b)
    return 1 if blockers else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
