#!/usr/bin/env python3
"""FM-AUDIT-EXPORT v1.0 -- one-command audit package builder for FOX MEDIA.

Builds ZIP archives for the independent ChatGPT audit from a project folder
(e.g. the NOCT character package) without touching the originals.

    python3 export.py                  # project "noct", settings from config.json
    python3 export.py --project noct --source /path/to/copy --out /tmp/out

Pipeline: inventory -> exclusions (cache/temp/secret-named files) -> secret &
personal-data scan (stops the export on any finding, nothing is written) ->
pack into archives under the size limit -> verify every ZIP (CRC + SHA-256
of every member against the source) -> verify originals unchanged ->
AUDIT_MANIFEST.json + AUDIT_SUMMARY.md.

Standard library only. Read-only access to the source folder.
Exit codes: 0 PASS, 1 PASS_WITH_WARNINGS, 2 BLOCKED_SECRET, 3 FAIL.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
import zipfile
from pathlib import Path

TOOL = "FM-AUDIT-EXPORT"
TOOL_VERSION = "1.0.0"
HERE = Path(__file__).resolve().parent
MB = 1024 * 1024

# ---------------------------------------------------------------- secret rules
# (name, regex). Values found are never printed or stored: only file, line, rule.
SECRET_RULES = [
    ("private_key_block", r"-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----"),
    ("aws_access_key", r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    ("github_token", r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36,}\b|\bgithub_pat_[A-Za-z0-9_]{60,}\b"),
    ("openai_anthropic_key", r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_\-]{20,}\b"),
    ("google_api_key", r"\bAIza[0-9A-Za-z_\-]{35}\b"),
    ("slack_token", r"\bxox[abprs]-[A-Za-z0-9\-]{10,}\b"),
    ("stripe_key", r"\b(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16,}\b"),
    ("telegram_bot_token", r"\b\d{8,10}:AA[A-Za-z0-9_\-]{33}\b"),
    ("jwt", r"\beyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\b"),
    ("url_with_credentials", r"\b[a-z][a-z0-9+.\-]*://[^\s/:@'\"]+:[^\s/@'\"]{3,}@[^\s'\"]+"),
    # key = "literal value" (not a function call, env lookup or placeholder)
    ("hardcoded_credential",
     r"(?i)\b[\w\-]*(?:api[_\-]?key|secret|passw(?:or)?d|pwd|token|auth[_\-]?key|access[_\-]?key|client[_\-]?secret|bearer)[\w\-]*"
     r"\s*[:=]\s*['\"]([^'\"\s]{8,})['\"]"),
    ("bearer_header", r"(?i)\bauthorization\s*[:=]\s*['\"]?bearer\s+[A-Za-z0-9._\-]{20,}"),
]
PII_RULES = [
    ("email_address", r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"),
    ("phone_number", r"(?<![\w+])\+\d{1,3}[ \-]?\(?\d{2,4}\)?[ \-]?\d{3}[ \-]?\d{2,4}(?:[ \-]?\d{2,4})?\b"),
    ("iban", r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}\b"),
    ("payment_card", r"\b(?:\d{4}[ \-]){3}\d{4}\b"),
]
# Values that are obviously placeholders, not secrets.
PLACEHOLDER = re.compile(r"(?i)^(?:x{4,}|\*{3,}|<[^>]+>|\$\{?[A-Z_]+\}?|changeme|example|your[_\-]?\w*|dummy|placeholder|redacted|none|null|test(?:ing)?)$")
EMAIL_OK = re.compile(r"(?i)@(?:example\.(?:com|org|net)|anthropic\.com|users\.noreply\.github\.com)$")

COMPILED = [(n, re.compile(p), "secret") for n, p in SECRET_RULES] + [(n, re.compile(p), "personal_data") for n, p in PII_RULES]


# ---------------------------------------------------------------- helpers
def glob_to_re(pattern: str) -> re.Pattern:
    """Posix glob with ** (any depth), * and ? (inside one path segment)."""
    out, i = [], 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?"); i += 3
        elif pattern.startswith("**", i):
            out.append(".*"); i += 2
        elif pattern[i] == "*":
            out.append("[^/]*"); i += 1
        elif pattern[i] == "?":
            out.append("[^/]"); i += 1
        else:
            out.append(re.escape(pattern[i])); i += 1
    return re.compile("^" + "".join(out) + "$")


def matches_any(rel: str, patterns) -> str | None:
    for p in patterns:
        if glob_to_re(p).match(rel):
            return p
    return None


def name_matches(name: str, patterns) -> str | None:
    low = name.lower()
    for p in patterns:
        if glob_to_re(p.lower()).match(low):
            return p
    return None


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(MB), b""):
            h.update(chunk)
    return h.hexdigest()


def human(n: int) -> str:
    return f"{n / MB:.2f} MB" if n >= MB else f"{n / 1024:.1f} KB"


def mask(value: str) -> str:
    return (value[:3] + "***") if len(value) > 6 else "***"


# ---------------------------------------------------------------- stages
def inventory(src: Path, cfg: dict):
    """Walk the source read-only. Returns (candidates, excluded)."""
    ex = cfg["exclude"]
    cands, excluded = [], []
    for root, dirs, files in os.walk(src, followlinks=False):
        rroot = Path(root)
        keep = []
        for d in sorted(dirs):
            rel = (rroot / d).relative_to(src).as_posix()
            if d in ex["dirs"]:
                for fr, _, ff in os.walk(rroot / d):
                    for f in ff:
                        p = Path(fr) / f
                        excluded.append(entry(src, p, "excluded", "cache/temp directory: " + d))
            elif (rroot / d).is_symlink():
                excluded.append({"path": rel + "/", "size": 0, "sha256": None, "status": "excluded", "reason": "symlinked directory (not followed)"})
            else:
                keep.append(d)
        dirs[:] = keep
        for f in sorted(files):
            p = rroot / f
            if p.is_symlink():
                excluded.append({"path": p.relative_to(src).as_posix(), "size": 0, "sha256": None, "status": "excluded", "reason": "symlink (not followed)"})
                continue
            hit = name_matches(f, ex["secret_file_globs"])
            if hit:
                # never read or hash a file that looks like a credentials store
                excluded.append({"path": p.relative_to(src).as_posix(), "size": p.stat().st_size, "sha256": None,
                                 "status": "excluded", "reason": f"secret/private-config file name ({hit}) - not read"})
                continue
            hit = name_matches(f, ex["temp_globs"])
            if hit:
                excluded.append(entry(src, p, "excluded", f"temp/cache file ({hit})"))
                continue
            cands.append(p)
    return cands, excluded


def entry(src: Path, p: Path, status: str, reason: str | None = None) -> dict:
    e = {"path": p.relative_to(src).as_posix(), "size": p.stat().st_size, "sha256": sha256_file(p), "status": status}
    if reason:
        e["reason"] = reason
    return e


def scan_file(p: Path, rel: str, cfg: dict, allow: list) -> list:
    """Scan text files for secrets/personal data. Returns findings (values masked)."""
    ext = p.suffix.lower()
    if ext not in cfg["text_extensions"]:
        return []
    if p.stat().st_size > cfg["max_text_scan_mb"] * MB:
        return [{"path": rel, "line": 0, "rule": "too_large_to_scan", "kind": "secret", "sample": ""}]
    text = p.read_bytes().decode("utf-8", errors="replace")
    found = []
    for ln, line in enumerate(text.splitlines(), 1):
        for name, rx, kind in COMPILED:
            for m in rx.finditer(line):
                val = m.group(m.lastindex or 0) if m.lastindex else m.group(0)
                if name == "hardcoded_credential" and PLACEHOLDER.match(val):
                    continue
                if name == "email_address" and EMAIL_OK.search(val):
                    continue
                if any(a.get("path") == rel and a.get("rule") == name and a.get("line") in (None, ln) for a in allow):
                    continue
                found.append({"path": rel, "line": ln, "rule": name, "kind": kind, "sample": mask(val)})
    return found


def plan_archives(files: list, arch_cfg: list, prefix: str, cfg: dict):
    """Assign files to archives, split by size limit. files: list of dict(path,size,abs)."""
    limit = int(cfg["max_archive_mb"] * MB)
    groups = {a["id"]: [] for a in arch_cfg}
    unassigned = []
    for f in files:
        for a in arch_cfg:
            if matches_any(f["path"], a["include"]):
                groups[a["id"]].append(f); f["group"] = a["id"]
                break
        else:
            unassigned.append(f)
    plan, warnings = [], []
    for a in arch_cfg:
        items = sorted(groups[a["id"]], key=lambda x: x["path"])
        big = [x for x in items if x["size"] > limit]
        normal = [x for x in items if x["size"] <= limit]
        parts, cur, cur_size = [], [], 0
        for x in normal:
            # conservative estimate: stored size + zip header overhead
            est = x["size"] + 200 + 2 * len(x["path"])
            if cur and cur_size + est > limit:
                parts.append(cur); cur, cur_size = [], 0
            cur.append(x); cur_size += est
        if cur:
            parts.append(cur)
        base = f"{prefix}_{a['id']}"
        for i, part in enumerate(parts, 1):
            name = f"{base}.zip" if len(parts) == 1 else f"{base}_part{i:02d}.zip"
            plan.append({"archive": name, "group": a["id"], "title": a["title"], "files": part, "kind": "normal"})
        for x in big:
            stem = re.sub(r"[^A-Za-z0-9_\-]+", "_", Path(x["path"]).stem)
            name = f"{base}_BIG_{stem}.zip"
            plan.append({"archive": name, "group": a["id"], "title": a["title"] + " (large file, separate archive)", "files": [x], "kind": "big"})
            warnings.append(f"{x['path']} ({human(x['size'])}) is larger than the {cfg['max_archive_mb']} MB limit -> moved to its own archive {name}"
                            + (" and split into byte chunks" if cfg["oversize_policy"] == "split_bytes" else " (archive exceeds the limit)"))
        if not items:
            warnings.append(f"archive group {a['id']} matched no files")
    return plan, unassigned, warnings


def write_zip(path: Path, files: list, src: Path, cfg: dict):
    store = set(cfg["store_extensions"])
    with zipfile.ZipFile(path, "w", allowZip64=True) as z:
        for f in files:
            p = src / f["path"]
            ctype = zipfile.ZIP_STORED if p.suffix.lower() in store else zipfile.ZIP_DEFLATED
            zi = zipfile.ZipInfo.from_file(p, arcname=f["path"])
            zi.compress_type = ctype
            with open(p, "rb") as fin, z.open(zi, "w", force_zip64=f["size"] > 2 * 1024 ** 3) as fout:
                for chunk in iter(lambda: fin.read(MB), b""):
                    fout.write(chunk)


def verify_zip(path: Path, files: list) -> dict:
    """Reopen archive, CRC-test all members, re-hash every member vs source SHA-256."""
    res = {"crc_test": "FAIL", "members_expected": len(files), "members_found": 0, "sha256_match": 0, "errors": []}
    try:
        with zipfile.ZipFile(path) as z:
            bad = z.testzip()
            if bad:
                res["errors"].append(f"CRC error in {bad}")
            else:
                res["crc_test"] = "PASS"
            names = set(z.namelist())
            res["members_found"] = len(names)
            for f in files:
                if f["path"] not in names:
                    res["errors"].append(f"missing member {f['path']}"); continue
                h = hashlib.sha256()
                with z.open(f["path"]) as m:
                    for chunk in iter(lambda: m.read(MB), b""):
                        h.update(chunk)
                if h.hexdigest() == f["sha256"]:
                    res["sha256_match"] += 1
                else:
                    res["errors"].append(f"SHA-256 mismatch {f['path']}")
            extra = names - {f["path"] for f in files}
            if extra:
                res["errors"].append(f"unexpected members: {sorted(extra)}")
    except zipfile.BadZipFile as e:
        res["errors"].append(f"bad zip: {e}")
    res["status"] = "PASS" if not res["errors"] and res["crc_test"] == "PASS" else "FAIL"
    return res


def split_bytes(path: Path, chunk_mb: float) -> list:
    size = int(chunk_mb * MB)
    parts = []
    with open(path, "rb") as f:
        i = 1
        while True:
            data = f.read(size)
            if not data:
                break
            pp = path.with_name(f"{path.name}.{i:03d}")
            pp.write_bytes(data)
            parts.append({"file": pp.name, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()})
            i += 1
    path.unlink()  # remove only our own just-created archive; source files are never touched
    return parts


# ---------------------------------------------------------------- main
def run(args) -> int:
    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    if args.max_mb:
        cfg["max_archive_mb"] = args.max_mb
    if args.oversize:
        cfg["oversize_policy"] = args.oversize
    proj = cfg["projects"].get(args.project)
    if not proj:
        print(f"Unknown project '{args.project}'. Known: {', '.join(cfg['projects'])}"); return 3
    base = Path(args.base or os.environ.get("FOX_MEDIA_ROOT") or cfg["base_dir"])
    src = Path(args.source).resolve() if args.source else (base / proj["source"]).resolve()
    if not src.is_dir():
        print(f"Source folder not found: {src}"); return 3
    now = dt.datetime.now(dt.timezone.utc)
    stamp = now.strftime("%Y%m%d-%H%M%S")
    version = args.version or proj["package_version"]
    out_root = Path(args.out) if args.out else base / cfg["output_dir"]
    out = (out_root / f"{proj['prefix']}_v{version}_{stamp}").resolve()
    if out == src or src in out.parents:
        print("Output folder must not be inside the source folder."); return 3
    out.mkdir(parents=True, exist_ok=False)

    print(f"{TOOL} v{TOOL_VERSION} | project {proj['prefix']} v{version}")
    print(f"Source (read-only): {src}")

    # 1. inventory + name-based exclusions
    cands, excluded = inventory(src, cfg)
    # 2. hash + secret/PII scan of every candidate (before anything is written)
    files, findings = [], []
    for p in cands:
        rel = p.relative_to(src).as_posix()
        files.append({"path": rel, "size": p.stat().st_size, "sha256": sha256_file(p)})
        findings += scan_file(p, rel, cfg, cfg["secret_scan"].get("allowlist", []))
    flagged = sorted({f["path"] for f in findings})

    manifest = {
        "tool": TOOL, "tool_version": TOOL_VERSION,
        "project": proj["name"], "project_key": args.project, "package_version": version,
        "export_date_utc": now.isoformat(timespec="seconds"),
        "source_folder": proj["source"] if not args.source else "(custom --source)",
        "limits": {"max_archive_mb": cfg["max_archive_mb"], "oversize_policy": cfg["oversize_policy"]},
        "archives": [], "files": [], "excluded": excluded, "warnings": [], "security_findings": findings,
        "originals_unchanged": None, "status": None,
    }

    if findings and cfg["secret_scan"].get("stop_on_finding", True):
        manifest["status"] = "BLOCKED_SECRET"
        for f in files:
            st = "blocked" if f["path"] in flagged else "not_exported"
            manifest["files"].append({**f, "status": st})
        finish(out, manifest)
        print("\nEXPORT STOPPED: potential secret / personal data found. No archives were created.")
        for f in findings:
            print(f"  ! {f['path']}:{f['line']}  rule={f['rule']} ({f['kind']})  value={f['sample']}")
        print("Fix or remove the value in the source (owner decision), or add a reviewed allowlist entry in config.json.")
        print(f"Manifest: {out / 'AUDIT_MANIFEST.json'}")
        return 2

    # 3. plan archives
    plan, unassigned, warns = plan_archives(files, proj["archives"], proj["prefix"], cfg)
    manifest["warnings"] += warns
    for u in unassigned:
        manifest["warnings"].append(f"{u['path']} matched no archive rule -> not exported")
    excl_secret = [e for e in excluded if "secret" in e["reason"]]
    for e in excl_secret:
        manifest["warnings"].append(f"{e['path']} excluded by secret/private-config name rule (not read)")

    # 4. write + verify
    ok = True
    for a in plan:
        zp = out / a["archive"]
        write_zip(zp, a["files"], src, cfg)
        ver = verify_zip(zp, a["files"])
        ok &= ver["status"] == "PASS"
        rec = {"archive": a["archive"], "group": a["group"], "title": a["title"], "size": zp.stat().st_size,
               "sha256": sha256_file(zp), "file_count": len(a["files"]), "verification": ver}
        if a["kind"] == "big" and cfg["oversize_policy"] == "split_bytes" and zp.stat().st_size > cfg["max_archive_mb"] * MB:
            rec["split_parts"] = split_bytes(zp, cfg["split_chunk_mb"])
            rec["join_command"] = f"cat {a['archive']}.* > {a['archive']}   (Windows: copy /b {a['archive']}.001+{a['archive']}.002+... {a['archive']})"
        manifest["archives"].append(rec)
    by_path = {f["path"]: a["archive"] for a in plan for f in a["files"]}
    for f in files:
        manifest["files"].append({**f, "status": "included" if f["path"] in by_path else "not_exported", "archive": by_path.get(f["path"])})

    # 5. originals unchanged?
    changed = [f["path"] for f in files if sha256_file(src / f["path"]) != f["sha256"]]
    manifest["originals_unchanged"] = not changed
    if changed:
        ok = False
        manifest["warnings"].append(f"source files changed during export: {changed}")

    manifest["status"] = "FAIL" if not ok else ("PASS_WITH_WARNINGS" if manifest["warnings"] else "PASS")
    finish(out, manifest)
    report(out, manifest)
    return {"PASS": 0, "PASS_WITH_WARNINGS": 1, "FAIL": 3}[manifest["status"]]


def finish(out: Path, m: dict):
    (out / "AUDIT_MANIFEST.json").write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    inc = [f for f in m["files"] if f["status"] == "included"]
    L = [f"# AUDIT PACKAGE — {m['project']}", "",
         f"- Tool: {m['tool']} v{m['tool_version']}",
         f"- Package version: {m['package_version']}",
         f"- Export date (UTC): {m['export_date_utc']}",
         f"- Status: **{m['status']}**",
         f"- Files included: {len(inc)} · excluded: {len(m['excluded'])}",
         f"- Originals unchanged after export: {m['originals_unchanged']}", "",
         "## Archives", "", "| Archive | Size | Files | SHA-256 | ZIP check |", "|---|---|---|---|---|"]
    for a in m["archives"]:
        v = a["verification"]
        L.append(f"| {a['archive']} | {human(a['size'])} | {a['file_count']} | `{a['sha256']}` | CRC {v['crc_test']}, SHA-256 {v['sha256_match']}/{v['members_expected']} → {v['status']} |")
        for s in a.get("split_parts", []):
            L.append(f"| ↳ {s['file']} | {human(s['size'])} | – | `{s['sha256']}` | byte chunk |")
    L += ["", "## Files", "", "| Path | Size | SHA-256 | Status | Archive |", "|---|---|---|---|---|"]
    for f in m["files"]:
        L.append(f"| {f['path']} | {human(f['size'])} | `{f['sha256']}` | {f['status']} | {f.get('archive') or '–'} |")
    L += ["", "## Excluded", ""] + ([f"- {e['path']} — {e['reason']}" for e in m["excluded"]] or ["- none"])
    L += ["", "## Security findings", ""] + ([f"- {s['path']}:{s['line']} — {s['rule']} ({s['kind']})" for s in m["security_findings"]] or ["- none"])
    L += ["", "## Warnings", ""] + ([f"- {w}" for w in m["warnings"]] or ["- none"])
    L += ["", "_Generated automatically. This is an export check by the CEO tool, not an independent audit verdict._", ""]
    (out / "AUDIT_SUMMARY.md").write_text("\n".join(L), encoding="utf-8")


def report(out: Path, m: dict):
    print(f"\nOutput folder: {out}")
    print(f"{'Archive':48} {'Size':>10} {'Files':>6}  ZIP check")
    for a in m["archives"]:
        v = a["verification"]
        print(f"{a['archive']:48} {human(a['size']):>10} {a['file_count']:>6}  {v['status']} (CRC {v['crc_test']}, SHA-256 {v['sha256_match']}/{v['members_expected']})")
        for s in a.get("split_parts", []):
            print(f"  -> {s['file']:45} {human(s['size']):>10}")
    inc = sum(1 for f in m["files"] if f["status"] == "included")
    print(f"\nFiles included: {inc} | excluded: {len(m['excluded'])} | originals unchanged: {m['originals_unchanged']}")
    print("Warnings:" if m["warnings"] else "Warnings: none")
    for w in m["warnings"]:
        print(f"  - {w}")
    print(f"Manifest: {out / 'AUDIT_MANIFEST.json'}\nSummary:  {out / 'AUDIT_SUMMARY.md'}\nSTATUS: {m['status']}")


def main():
    ap = argparse.ArgumentParser(description=f"{TOOL} v{TOOL_VERSION}")
    ap.add_argument("--project", default="noct", help="project key from config.json (default: noct)")
    ap.add_argument("--config", default=str(HERE / "config.json"))
    ap.add_argument("--base", help="FOX MEDIA root folder (default: config base_dir or $FOX_MEDIA_ROOT)")
    ap.add_argument("--source", help="override project source folder (e.g. a test copy)")
    ap.add_argument("--out", help="output root folder (default: <base>/audit/exports)")
    ap.add_argument("--version", help="package version label (default: from config)")
    ap.add_argument("--max-mb", type=float, help="archive size limit in MB (default: config)")
    ap.add_argument("--oversize", choices=["own_archive", "split_bytes"], help="what to do with files larger than the limit")
    sys.exit(run(ap.parse_args()))


if __name__ == "__main__":
    main()
