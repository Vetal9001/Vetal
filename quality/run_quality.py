#!/usr/bin/env python3
"""FOX-QUALITY-TEST-SUITE: run every FOX MEDIA component's tests from one command and record the evidence.

  python3 quality/run_quality.py --out DIR [--project-files /path/to/fox-media] [--wrangler PATH] [--video FILE]

Repository components are checked out from their git refs into temporary worktrees (nothing in your checkout changes).
Statuses and the release gate are defined in quality/policy.py. Exit 0 here means only "no unexpected failure and every
required check ran"; whether a release is allowed is decided by policy.py over results.json and the findings register.
"""
import argparse, datetime as dt, hashlib, json, os, pathlib, platform, shutil, subprocess, sys, tempfile

import policy

REPO = pathlib.Path(__file__).resolve().parent.parent
REFS = {  # component -> (immutable commit SHA, pull request)
    "noct-desk": ("2973671feb18bfd471b57432693b438f4fae7c6f", 2),
    "noct-desk-deployed": ("d259a10d81ca05f29eaa7c0e6df84de3594ae273", None),
    "audit-export": ("36a3eed8622f9490bcc8c869390d5f6fe32e48a1", 1),
    "compute-mesh": ("d4f6fe909674faba424acbe2b0d1a7f7514857de", 11),
    "blender-module": ("f3c7604ddb6ccab9423690012c6d7d674ef29130", 10),
    "distribution-gate": ("d80dcac3abcff68923762710a7a931489e880f21", 8),
    "qc-hardening": ("8fa2213006126489e702b4c80ffa1e3cd7e51fab", 4),
    "skill-deployer": ("d4a648feffe5e9438687abaac2a45703170c726a", 7),
    "distribution-gate-fix": ("b0d60f3767195d5d45cbbc6a19c9a457c4bd6099", None),
    "image-studio": ("1e3b9fe27cb311ab03553dc9d7fd0fb5aa3832c8", None),
}
REGISTER = REPO / "audit/FOX-MASTER-QUALITY-001/R5.1/FINDINGS_REGISTER.json"
OPTIONAL = {"real-d1", "real-telegram", "render", "performance-lab", "real-video", "project-files"}
RESULTS = []


def sh(cmd, cwd, log, timeout=900, env=None):
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, errors="replace", timeout=timeout, env=env, stdin=subprocess.DEVNULL)
        out, rc = p.stdout + p.stderr, p.returncode
    except (OSError, subprocess.TimeoutExpired) as e:
        out, rc = str(e), 99
    log.write_text(out)
    return rc, out


def count(out):
    import re
    for pat in (r"^# pass (\d+)", r"^Ran (\d+) tests?", r"(\d+) passed", r"caught (\d+)/", r"RESULT \w+ \((\d+)"):
        m = re.findall(pat, out, re.M)
        if m:
            return int(m[-1])
    return None


def add(component, check, status, ref="", tests=None, note="", log="", key=None, defect=None):
    rid = f"{component}/{key or check}"
    RESULTS.append(dict(id=rid, component=component, check=check, status=status, required=(key or "") not in OPTIONAL,
                        defect=defect, ref=ref, tests=tests, note=note, log=log))
    print(f"{status:15} {component:22} {check:28} {tests if tests is not None else ''} {note}", flush=True)


def secret_scan(log):
    """Pattern scan of every commit reachable in this clone. Patterns only: it cannot prove there is no secret."""
    import re
    rc, text = sh(["git", "log", "--all", "-p", "--no-color", "--text"], REPO, log)
    pats = (r"[0-9]{8,10}:[A-Za-z0-9_-]{35}(?![A-Za-z0-9_-])", r"gh[pousr]_[A-Za-z0-9]{36}", r"sk-[A-Za-z0-9]{32,}",
            r"AKIA[0-9A-Z]{16}", r"-----BEGIN [A-Z ]*PRIVATE KEY-----\n\+[A-Za-z0-9+/]{40}")
    hits = sum(len(re.findall(p, text)) for p in pats) if rc == 0 else None
    log.write_text(f"git log rc={rc} bytes={len(text)} hits={hits}\npatterns: {pats}\n")
    return hits


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    ap.add_argument("--project-files")
    ap.add_argument("--wrangler", default=shutil.which("wrangler"))
    ap.add_argument("--video")
    a = ap.parse_args()
    out = pathlib.Path(a.out).resolve()
    logs = out / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    findings = policy.load_findings(REGISTER) if REGISTER.exists() else {}
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="fox-quality-"))
    trees, shas, created = {}, {}, []
    try:
        for name, (expected_sha, _) in REFS.items():
            # Immutable source pin: fail closed if the exact commit is unavailable.
            ref = f"{expected_sha}^{{commit}}"
            p = subprocess.run(["git", "rev-parse", "--verify", ref], cwd=REPO, capture_output=True, text=True)
            if p.returncode or p.stdout.strip() != expected_sha:
                add(name, "checkout", "NOT_RUN", note=f"pinned commit {expected_sha} unavailable or mismatched")
                continue
            shas[name] = expected_sha
            subprocess.run(["git", "worktree", "add", "-q", "--detach", str(tmp / name), expected_sha], cwd=REPO, check=True)
            trees[name] = tmp / name
            created.append(tmp / name)
        # The working tree is the version under review for NOCT Desk.
        head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "noct-desk"], cwd=REPO, capture_output=True, text=True).stdout.strip()
        trees["noct-desk"], shas["noct-desk"] = REPO, head + ("+uncommitted" if dirty else "")

        def suite(component, check, sub, cmd, env=None, timeout=900):
            if component not in trees:
                return
            log = logs / f"{component}-{check}.log"
            rc, text = sh(cmd, trees[component] / sub, log, timeout, env)
            n = count(text)
            add(component, check, policy.classify(rc == 0 and bool(n), None, findings), shas[component], n, "" if n else "no tests detected", log.name)

        py = [sys.executable, "-B"]
        suite("noct-desk", "unit+regression(emulated)", "noct-desk", ["npm", "test"])
        suite("noct-desk", "quality-policy", "quality", [sys.executable, "-B", "-m", "unittest", "test_policy", "test_workflows", "test_base_gate"])
        suite("noct-desk", "gate-mutations", ".", py + ["quality/mutation_gate.py", "--out", str(out / "mutation")])
        suite("noct-desk", "budget-monitor", "noct-desk/tools", py + ["-m", "unittest", "test_d1_budget_monitor"])
        suite("noct-desk-deployed", "own-tests(emulated)", "noct-desk", ["npm", "test"])
        suite("audit-export", "tests", ".", py + ["fox-media/tools/fm-audit-export/tests/test_export.py"])
        suite("compute-mesh", "tests", "fox-media-pipeline", py + ["-m", "unittest", "discover", "-s", "compute_mesh/tests"])
        suite("blender-module", "tests", "fox-media-pipeline/blender", py + ["-m", "unittest", "discover", "-s", "tests"])
        suite("distribution-gate", "tests", ".", py + ["-m", "unittest", "discover", "-s", "tests"])
        suite("qc-hardening", "tests", "fox-media-pipeline/pipeline", py + ["-m", "unittest", "discover", "-s", "tests"])
        suite("distribution-gate-fix", "tests", ".", py + ["-m", "unittest", "discover", "-s", "tests"])
        suite("skill-deployer", "tests", ".", py + ["-m", "unittest", "tools.test_package_claude_skills", "tools.test_fox_skill_deployer"])  # as in its CI
        if a.wrangler:
            env = {**os.environ, "WRANGLER": a.wrangler}
            suite("noct-desk", "workerd+localD1 e2e+540", "noct-desk", py + ["test-local/run_local.py", "--harness"], env, 900)
        else:
            add("noct-desk", "workerd+localD1 e2e+540", "NOT_RUN", note="wrangler not available")
        baseline = logs / "baseline-comparison.log"
        rc, text = sh(py + ["quality/compare_baseline.py", "--out", str(out / "baseline")], REPO, baseline, 600)
        add("noct-desk", "baseline comparison b6a0cca", policy.classify(rc == 0, None, findings), shas["noct-desk"],
            note=text.strip().splitlines()[-1] if text.strip() else "", log=baseline.name)

        # Image studio: local wrangler dev with fake model and throw-away secrets. Needs `npm ci` (free download).
        if "image-studio" in trees and a.wrangler:
            d = trees["image-studio"] / "fox-image-mcp"
            log = logs / "image-studio-tests.log"
            rc, _ = sh(["npm", "ci", "--no-audit", "--no-fund"], d, logs / "image-studio-npm.log")
            if rc:
                add("image-studio", "local integration", "NOT_RUN", shas["image-studio"], note="npm ci failed", log="image-studio-npm.log")
            else:
                import secrets
                (d / ".dev.vars").write_text("".join(f"{k}={secrets.token_hex(24)}\n" for k in ("API_KEY", "EXPORT_KEY", "OWNER_PASSWORD", "LINK_SECRET", "GITHUB_TOKEN")))
                run = ('export WRANGLER_SEND_METRICS=false NO_PROXY=localhost,127.0.0.1 no_proxy=localhost,127.0.0.1\n'
                       'setsid npx --no-install wrangler dev -c wrangler.test.jsonc --port 8787 --local </dev/null >dev.log 2>&1 &\nW=$!\n'
                       'for i in $(seq 60); do curl -s -m 3 --noproxy "*" -o /dev/null http://127.0.0.1:8787/ && break; sleep 2; done\n'
                       'BASE=http://localhost:8787 timeout 400 python3 -B test/run_tests.py; rc=$?\nkill -- -$W 2>/dev/null\nexit $rc')
                rc, text = sh(["bash", "-c", run], d, log, 600)
                last = text.strip().splitlines()[-1] if text.strip() else ""
                add("image-studio", "local integration", policy.classify(rc == 0, None, findings), shas["image-studio"], note=last, log=log.name)
        else:
            add("image-studio", "local integration", "NOT_RUN", note="wrangler not available")

        # ---- probes: a known defect, tried against the real command-line gate of each version ----
        probe = ("import hashlib,json,subprocess,sys,tempfile,pathlib; sys.path.insert(0,'tools'); import distribution_gate as g\n"
                 "m={'release_id':'x','status':'APPROVED_FOR_MANUAL_PUBLISH','assets':[{'platform':'tiktok','file':'no/such/file.mp4','sha256':'0'*64,'size_bytes':1,'caption':'c','title':'t','source_dossier':'d','qc_status':'PASS','rights_status':'PASS','factual_status':'PASS','file_exists':True}]}\n"
                 "m['approval']={'approved':True,'release_digest':g.canonical_digest(m),'target_platforms':['tiktok'],'approved_by':'anyone','approved_at':'now'}\n"
                 "d=pathlib.Path(tempfile.mkdtemp()); (d/'m.json').write_text(json.dumps(m))\n"
                 "r=subprocess.run([sys.executable,'tools/distribution_gate.py',str(d/'m.json')],capture_output=True,text=True)\n"
                 "print(r.returncode, r.stdout, r.stderr); sys.exit(0 if r.returncode==1 and 'cannot be read' in r.stderr+r.stdout else 1)")
        for comp, label in (("distribution-gate", "PR #8 as is"), ("distribution-gate-fix", "R5.1 QB-03 branch")):
            if comp in trees:
                log = logs / f"{comp}-probe.log"
                rc, _ = sh(py + ["-c", probe], trees[comp], log)
                add(comp, f"missing file refused ({label})", policy.classify(rc == 0, "QB-03", findings), shas[comp],
                    note="" if rc == 0 else "approves a release whose file does not exist", log=log.name, key="probe", defect="QB-03")

        hits = secret_scan(logs / "secret-scan.log")
        add("repository", "secret pattern scan", "NOT_RUN" if hits is None else policy.classify(hits == 0, None, findings),
            head, note=f"{hits} hits", log="secret-scan.log")

        video = a.video
        if video and "qc-hardening" in trees:
            log = logs / "qc-real-file.log"
            rc, text = sh(py + [str(trees["qc-hardening"] / "fox-media-pipeline/pipeline/fox_qc.py"), video], REPO, log, 900)
            h = hashlib.sha256(pathlib.Path(video).read_bytes()).hexdigest()
            add("qc-hardening", "real video file", policy.classify(rc == 0, None, findings), shas["qc-hardening"], note=f"{os.path.basename(video)} sha256={h[:16]}", log=log.name, key="real-video")
        else:
            add("qc-hardening", "real video file", "NOT_RUN", note="no --video", key="real-video")

        # ---- components that exist only in project files (not under version control) ----
        pf = pathlib.Path(a.project_files) if a.project_files else None
        if pf and pf.is_dir():
            work = tmp / "pf"
            work.mkdir()
            for d in ("tools", "CORE"):
                shutil.copytree(pf / d, work / d, ignore=shutil.ignore_patterns("__pycache__", "*.mp4", "*.zip"))
            (work / "line").mkdir()
            for f in ("tests", "versions"):
                shutil.copytree(pf / "production-line/PL-PREP" / f, work / "line" / f, ignore=shutil.ignore_patterns("__pycache__"))
            for f in (pf / "production-line/PL-PREP").glob("*.py"):
                shutil.copy(f, work / "line" / f.name)
            shutil.copytree(pf / "radar/retro", work / "radar")
            for component, check, sub, cmd, src in (
                ("watchdog-min", "tests", "tools/watchdog_min", ["tests/test_watchdog_min.py"], "tools/watchdog_min/watchdog_min.py"),
                ("production-line", "unit tests (no render)", "line", ["tests/test_v03_units.py"], "production-line/PL-PREP/segment_renderer.py"),
                ("architecture", "schema examples", "CORE/schemas/v1", ["-I", "tests/check_examples.py"], "CORE/FOX_MEDIA_ARCHITECTURE_v1.3.md"),
                ("trend-radar", "retro reproducible", "radar", ["radar_retro.py", "cases_retro_v1.json", "out.json"], "radar/retro/radar_retro.py"),
            ):
                log = logs / f"{component}.log"
                rc, text = sh(py + cmd, work / sub, log)
                ref = "file-sha256 " + hashlib.sha256((pf / src).read_bytes()).hexdigest()[:12]
                add(component, check, policy.classify(rc == 0, None, findings), ref, count(text), "NOT in git", log.name)
        else:
            add("project-files components", "all", "NOT_RUN", note="no --project-files", key="project-files")
        add("production-line", "render integration", "NOT_RUN", note="needs pycairo/Kokoro models and a long render", key="render")
        add("performance-lab", "any", "NOT_RUN", note="component does not exist", key="performance-lab")
        add("noct-desk", "real Cloudflare D1", "NOT_RUN", note="OWNER APPROVAL REQUIRED: separate test database", key="real-d1")
        add("noct-desk", "real Telegram (this version)", "NOT_RUN", note="OWNER APPROVAL REQUIRED: not deployed", key="real-telegram")
    finally:
        for d in created:  # only the worktrees this run created
            subprocess.run(["git", "worktree", "remove", "--force", str(d)], cwd=REPO, capture_output=True)
        shutil.rmtree(tmp, ignore_errors=True)

    meta = dict(run_utc=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), python=platform.python_version(),
                node=subprocess.run(["node", "--version"], capture_output=True, text=True).stdout.strip(),
                head_sha=subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip(),
                run_id=os.environ.get("GITHUB_RUN_ID", "local"))
    n = {s: sum(r["status"] == s for r in RESULTS) for s in policy.STATUSES}
    (out / "results.json").write_text(json.dumps(dict(meta=meta, refs=shas, counts=n, results=RESULTS), indent=1, ensure_ascii=False))
    (out / "SUMMARY.md").write_text(summary_md(meta, n, RESULTS))
    print(n)
    problems = policy.suite_failures(RESULTS)
    for x in problems:
        print("SUITE:", x)
    return 1 if problems else 0


def summary_md(meta, n, results):
    lines = [f"Run {meta['run_id']}, commit {meta['head_sha']}, {meta['run_utc']} (node {meta['node']}, python {meta['python']})", "",
             " / ".join(f"{k} {v}" for k, v in n.items()), "",
             "| Component | Check | Status | Tests | Version | Note |", "|---|---|---|---|---|---|"]
    lines += [f"| {r['component']} | {r['check']} | {r['status']} | {r['tests'] or ''} | {r['ref']} | {r['note']} |" for r in results]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sys.exit(main())
