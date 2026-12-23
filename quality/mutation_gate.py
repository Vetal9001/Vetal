#!/usr/bin/env python3
"""FQ-07 mutation run: weaken the gate on purpose in a copy and require the tests to notice.
  python3 quality/mutation_gate.py --out DIR      # exit 0 only if every mutant is caught and the original passes
"""
import argparse, json, pathlib, shutil, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
P, Q, B, S = "quality/policy.py", ".github/workflows/fox-quality.yml", ".github/workflows/release-gate-base.yml", "quality/run_gate.sh"
MUTANTS = [
    ("P2/P3 rule widened to P1", P, 'NON_BLOCKING_SEVERITIES = ("P2", "P3")', 'NON_BLOCKING_SEVERITIES = ("P1", "P2", "P3")'),
    ("FIXED_NOT_VERIFIED counts as closed", P, 'CLOSED_STATES = ("CLOSED_VERIFIED", "NOT_APPLICABLE")', 'CLOSED_STATES = ("CLOSED_VERIFIED", "NOT_APPLICABLE", "FIXED_NOT_VERIFIED")'),
    ("closure no longer needs the base register", P, 'closed = bool(h and b and h["final_state"] in CLOSED_STATES and b["final_state"] in CLOSED_STATES)', 'closed = bool(h and h["final_state"] in CLOSED_STATES)'),
    ("head severity wins over base", P, 'severity = strictest(*(x["severity"] for x in (h, b) if x), SEVERITY_FLOOR.get(fid))', 'severity = (h or b)["severity"]'),
    ("severity floor removed", P, 'if x), SEVERITY_FLOOR.get(fid))', 'if x))'),
    ("deleted base findings ignored", P, 'for fid in set(head) | set(base or {}):', 'for fid in set(head):'),
    ("required findings not enforced", P, 'for fid in SEVERITY_FLOOR if fid not in head]', 'for fid in SEVERITY_FLOOR if False]'),
    ("missing base register accepted", P, 'out.append("no base-branch register: closures cannot be confirmed independently")', 'pass'),
    ("EXPECTED_DEFECT treated as pass", P, 'if r["status"] == "EXPECTED_DEFECT":', 'if False:'),
    ("absent required check accepted", P, 'for c in REQUIRED_CHECKS if c not in ran]', 'for c in REQUIRED_CHECKS if False]'),
    ("stale results accepted", P, 'if not expect_sha or data["meta"]["head_sha"] != expect_sha:', 'if False:'),
    ("evaluation error opens the gate", P, 'return [f"cannot evaluate: {type(e).__name__}: {e}"]', 'return []'),
    ("duplicate JSON keys accepted", P, 'if len(keys) != len(set(keys)):', 'if False:'),
    ("unverified CLOSED_VERIFIED accepted", P, 'if f["final_state"] == "CLOSED_VERIFIED" and not', 'if False and not'),
    ("paths filter added to the gate", Q, "  pull_request:\n", '  pull_request:\n    paths: ["noct-desk/**"]\n'),
    ("gate job skippable", Q, "reported to GitHub as success.\n    if: always()\n", "reported to GitHub as success.\n    if: false\n"),
    ("gate failure ignored", Q, 'run: bash quality/run_gate.sh /tmp/fq-out/results.json "$BASE_SHA" "$HEAD_SHA"', 'run: bash quality/run_gate.sh /tmp/fq-out/results.json "$BASE_SHA" "$HEAD_SHA" || true'),
    ("default-branch gate checks out PR code", B, 'ref: "${{ github.event.pull_request.base.sha }}"', 'ref: "${{ github.event.pull_request.head.sha }}"'),
    ("base gate missing accepted by the script", S, 'echo "RELEASE GATE: BLOCKED (the base branch has no gate to confirm against)"; rc=1', 'true'),

    ("PR may change trusted CI files", "quality/base_gate.py", 'if p.startswith(".github/"):', 'if False:'),
    ("rename hides a removed trusted file", B, 'git diff -z --no-renames', 'git diff -z'),
    ("file list quoted by git", B, 'git diff -z --no-renames', 'git diff --no-renames'),
    ("test redirection files accepted", "quality/base_gate.py", 'if name == ".npmrc" or', 'if False and'),
    ("base workflow fetches from a wrong host", B, 'https://github.com/${HEAD_REPO}.git', 'https://${HEAD_REPO}.git'),
    ("wrong PR head SHA accepted", "quality/base_gate.py", 'and r.get("head_sha") == head_sha', 'and True'),
    ("failed tests job accepted", "quality/base_gate.py", 'if job.get("conclusion") != "success":', 'if False:'),
    ("wrong workflow file accepted", "quality/base_gate.py", 'and _workflow_path(r) == TEST_WORKFLOW_PATH', 'and True'),
    ("base workflow skips protected-path check", B, 'python3 quality/base_gate.py --check-paths /tmp/changed-files.txt', 'echo skip trusted path check'),
    ("base workflow skips trusted tests check", B, 'python3 quality/base_gate.py --verify-tests --head-sha "$HEAD_SHA" --wait-seconds 600', 'echo skip trusted tests check'),
]


def tests(tree):
    p = subprocess.run([sys.executable, "-B", "-m", "unittest", "test_policy", "test_workflows", "test_base_gate"], cwd=tree / "quality",
                       capture_output=True, text=True, timeout=300)
    return p.returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    out = pathlib.Path(ap.parse_args().out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)

        def fresh(name):
            tree = tmp / name
            for d in ("quality", ".github"):
                shutil.copytree(ROOT / d, tree / d, ignore=shutil.ignore_patterns("__pycache__"))
            return tree

        original_ok = tests(fresh("original")) == 0
        for i, (label, rel, old, new) in enumerate(MUTANTS):
            tree = fresh(f"m{i}")
            text = (tree / rel).read_text()
            if text.count(old) < 1:
                rows.append((label, rel, "NOT APPLIED"))
                continue
            (tree / rel).write_text(text.replace(old, new, 1))
            rows.append((label, rel, "CAUGHT" if tests(tree) != 0 else "SURVIVED"))
    caught = sum(r[2] == "CAUGHT" for r in rows)
    lines = ["# MUTATION_REPORT (generated by quality/mutation_gate.py)", "",
             f"Original: tests {'pass' if original_ok else 'FAIL'}. Mutants caught: {caught} of {len(rows)}.", "",
             "| Mutation | File | Result |", "|---|---|---|"] + [f"| {a} | {b} | {c} |" for a, b, c in rows]
    (out / "MUTATION_REPORT.md").write_text("\n".join(lines) + "\n")
    print(f"caught {caught}/{len(rows)}, original {'ok' if original_ok else 'FAILS'}")
    for r in rows:
        if r[2] != "CAUGHT":
            print(" ", r)
    return 0 if original_ok and caught == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
