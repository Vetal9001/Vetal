#!/usr/bin/env python3
"""FM-AUDIT-EXPORT v1.2.1 -- one-command audit package builder for FOX MEDIA.

    python3 export.py                       # project "noct", settings from config.json
    python3 export.py --project noct --source /path/to/copy --out /tmp/out
    python3 export.py --verify <export folder>   # re-check a finished package
    python3 export.py --strict              # anything not fully verified -> INCOMPLETE

Pipeline (v1.2):
  1 snapshot  : inventory + stat of every source file; Git snapshot when the source is inside a Git repo
  2 staging   : every file is copied ONCE into a private staging folder while hashing; stat before/after
                the copy must match. Everything after this point reads only the staged copy (TOCTOU guard)
  3 classify  : per-file scan class + verification level (fmae_scan); strict decoding, bounded parsers
  4 gate      : any secret/PII finding -> BLOCKED_SECRET, nothing written
  5 pack      : ZIPs built from the staged copies, size limit, oversize policy
  6 verify    : every ZIP reopened: member set, duplicates, unsafe names, CRC, SHA-256 vs staged hash
  7 re-check  : originals re-hashed (and Git snapshot re-taken); any change -> FAIL
  8 manifest  : canonical JSON, sealed with manifest_sha256 (+ AUDIT_MANIFEST.sha256 file)

Exit codes: 0 PASS, 1 PASS_WITH_WARNINGS, 2 BLOCKED_SECRET, 3 FAIL, 4 INCOMPLETE (strict mode).
PASS only if every included file is FULLY verified and there is no warning.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from collections import Counter
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fmae_scan as S  # noqa: E402
import fmae_integrity as I  # noqa: E402

TOOL = "FM-AUDIT-EXPORT"
TOOL_VERSION = "1.2.1"
MB = 1024 * 1024
EXIT = {"PASS": 0, "PASS_WITH_WARNINGS": 1, "BLOCKED_SECRET": 2, "FAIL": 3, "INCOMPLETE": 4}

# Test hooks: tests may register callables to simulate concurrent changes (TOCTOU tests).
HOOKS: dict = {}


def _hook(name, *a):
    fn = HOOKS.get(name)
    if fn:
        fn(*a)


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


def tool_path(name: str) -> str | None:
    return shutil.which(name)


# ---------------------------------------------------------------- inventory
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
                        excluded.append(entry(src, Path(fr) / f, "excluded", "cache/temp directory: " + d))
            elif (rroot / d).is_symlink():
                excluded.append({"path": rel + "/", "size": 0, "sha256": None, "status": "excluded", "reason": "symlinked directory (not followed)"})
            else:
                keep.append(d)
        dirs[:] = keep
        for f in sorted(files):
            p = rroot / f
            rel = p.relative_to(src).as_posix()
            if p.is_symlink():
                excluded.append({"path": rel, "size": 0, "sha256": None, "status": "excluded", "reason": "symlink (not followed)"})
                continue
            hit = name_matches(f, ex["secret_file_globs"])
            if hit:
                # never read or hash a file that looks like a credentials store
                excluded.append({"path": rel, "size": p.stat().st_size, "sha256": None,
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


# ---------------------------------------------------------------- scanning

def stat_sig(p: Path) -> tuple:
    st = p.stat()
    return (st.st_size, st.st_mtime_ns, st.st_ino)


def stage_copy(src_file: Path, dst: Path) -> tuple[str, int]:
    """Copy src -> dst in one read pass, hashing the bytes actually written."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    h, n = hashlib.sha256(), 0
    with open(src_file, "rb") as fi, open(dst, "wb") as fo:
        for chunk in iter(lambda: fi.read(MB), b""):
            h.update(chunk); fo.write(chunk); n += len(chunk)
    return h.hexdigest(), n


def find_git_root(p: Path) -> Path | None:
    try:
        r = subprocess.run(["git", "-C", str(p), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
        return Path(r.stdout.strip()) if r.returncode == 0 else None
    except FileNotFoundError:
        return None


def ffprobe_info(p: Path) -> dict | None:
    exe = tool_path("ffprobe")
    if not exe:
        return None
    try:
        r = subprocess.run([exe, "-v", "error", "-show_entries",
                            "format=duration,bit_rate:stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate",
                            "-of", "json", str(p)], capture_output=True, text=True, timeout=60)
        js = json.loads(r.stdout or "{}")
    except Exception:
        return None
    info = {"duration_s": round(float(js.get("format", {}).get("duration", 0) or 0), 3),
            "bit_rate": int(js.get("format", {}).get("bit_rate", 0) or 0)}
    for s in js.get("streams", []):
        if s.get("codec_type") == "video" and "video" not in info:
            info["video"] = f"{s.get('codec_name')} {s.get('width')}x{s.get('height')} {s.get('r_frame_rate')}"
            info["width"], info["height"], info["fps"] = s.get("width"), s.get("height"), s.get("r_frame_rate")
        if s.get("codec_type") == "audio" and "audio" not in info:
            info["audio"] = f"{s.get('codec_name')} {s.get('sample_rate')} Hz"
    return info



def plan_archives(files: list, arch_cfg: list, prefix: str, cfg: dict):
    """Assign files to archives, split by size limit. Returns (plan, big_files, unassigned, warnings)."""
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
    plan, bigs, warnings = [], [], []
    for a in arch_cfg:
        items = sorted(groups[a["id"]], key=lambda x: x["path"])
        normal = [x for x in items if x["size"] <= limit]
        bigs += [(a, x) for x in items if x["size"] > limit]
        parts, cur, cur_size = [], [], 0
        for x in normal:
            est = x["size"] + 200 + 2 * len(x["path"])  # conservative: stored size + headers
            if cur and cur_size + est > limit:
                parts.append(cur); cur, cur_size = [], 0
            cur.append(x); cur_size += est
        if cur:
            parts.append(cur)
        base = f"{prefix}_{a['id']}"
        for i, part in enumerate(parts, 1):
            name = f"{base}.zip" if len(parts) == 1 else f"{base}_part{i:02d}.zip"
            plan.append({"archive": name, "group": a["id"], "title": a["title"], "files": part, "kind": "normal"})
        if not items:
            warnings.append(f"archive group {a['id']} matched no files")
    return plan, bigs, unassigned, warnings


def write_zip(path: Path, files: list, src_of, cfg: dict):
    """files: list of dict with 'path' (arcname); src_of(f) -> real Path to read."""
    store = set(cfg["store_extensions"])
    with zipfile.ZipFile(path, "w", allowZip64=True) as z:
        for f in files:
            p = src_of(f)
            ctype = zipfile.ZIP_STORED if p.suffix.lower() in store else zipfile.ZIP_DEFLATED
            zi = zipfile.ZipInfo.from_file(p, arcname=f["path"])
            zi.compress_type = ctype
            with open(p, "rb") as fin, z.open(zi, "w", force_zip64=f["size"] > 2 * 1024 ** 3) as fout:
                for chunk in iter(lambda: fin.read(MB), b""):
                    fout.write(chunk)


def verify_zip(path: Path, files: list) -> dict:
    """Reopen archive and check: readable central directory, no duplicate or unsafe member names,
    exact member set, CRC of every member, SHA-256 of every member vs expected (staged) hash."""
    res = {"crc_test": "FAIL", "members_expected": len(files), "members_found": 0, "sha256_match": 0, "errors": []}
    try:
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            res["members_found"] = len(names)
            dups = sorted(n for n, count in Counter(names).items() if count > 1)
            if dups:
                res["errors"].append(f"duplicate members: {dups}")
            unsafe = [n for n in names if n.startswith("/") or ".." in PurePosixPath(n).parts or "\\" in n]
            if unsafe:
                res["errors"].append(f"unsafe member paths: {unsafe}")
            try:
                bad = z.testzip()
            except Exception as e:  # truncated / corrupted data
                bad = f"<{type(e).__name__}: {e}>"
            if bad:
                res["errors"].append(f"CRC/read error in {bad}")
            else:
                res["crc_test"] = "PASS"
            nameset = set(names)
            for f in files:
                if f["path"] not in nameset:
                    res["errors"].append(f"missing member {f['path']}"); continue
                h = hashlib.sha256()
                try:
                    with z.open(f["path"]) as m:
                        for chunk in iter(lambda: m.read(MB), b""):
                            h.update(chunk)
                except Exception as e:
                    res["errors"].append(f"read error {f['path']}: {type(e).__name__}"); continue
                if h.hexdigest() == f["sha256"]:
                    res["sha256_match"] += 1
                else:
                    res["errors"].append(f"SHA-256 mismatch {f['path']}")
            extra = nameset - {f["path"] for f in files}
            if extra:
                res["errors"].append(f"unexpected members: {sorted(extra)}")
    except (zipfile.BadZipFile, OSError, EOFError) as e:
        res["errors"].append(f"bad zip: {e}")
    res["status"] = "PASS" if not res["errors"] and res["crc_test"] == "PASS" else "FAIL"
    return res


def split_and_verify(zp: Path, files: list, chunk_mb: float, src_rec: dict) -> dict:
    """Split our own just-written ZIP into byte chunks, reassemble into a temp file,
    verify size + SHA-256 + CRC + member hashes, then remove the temp and the source ZIP.
    Source project files are never touched."""
    size = int(chunk_mb * MB)
    parts = []
    with open(zp, "rb") as f:
        i = 1
        while True:
            data = f.read(size)
            if not data:
                break
            pp = zp.with_name(f"{zp.name}.{i:03d}")
            pp.write_bytes(data)
            parts.append({"file": pp.name, "index": i, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()})
            i += 1
    # reassembly check
    tmp = zp.with_name(zp.name + ".reassembly-check")
    h = hashlib.sha256()
    with open(tmp, "wb") as out:
        for prt in parts:
            data = (zp.parent / prt["file"]).read_bytes()
            h.update(data); out.write(data)
    ver = verify_zip(tmp, files)
    chk = {"joined_size": tmp.stat().st_size, "joined_sha256": h.hexdigest(),
           "size_match": tmp.stat().st_size == src_rec["size"],
           "sha256_match": h.hexdigest() == src_rec["sha256"],
           "zip_crc_test": ver["crc_test"], "members_sha256_match": f"{ver['sha256_match']}/{ver['members_expected']}"}
    chk["status"] = "PASS" if chk["size_match"] and chk["sha256_match"] and ver["status"] == "PASS" else "FAIL"
    tmp.unlink()
    zp.unlink()  # our own temporary archive; delivered form is the parts
    join = zp.with_name(zp.name + ".JOIN.txt")
    join.write_text(
        f"{zp.name} was split into {len(parts)} parts.\n"
        f"Join on macOS/Linux:  cat {zp.name}.0* > {zp.name}\n"
        f"Join on Windows:      copy /b " + "+".join(p["file"] for p in parts) + f" {zp.name}\n"
        f"Expected size:    {src_rec['size']} bytes\nExpected SHA-256: {src_rec['sha256']}\n", encoding="utf-8")
    return {"parts": parts, "reassembly_check": chk, "join_file": join.name,
            "join_command": f"cat {zp.name}.0* > {zp.name}"}


def make_review_copy(src: Path, dst: Path, limit_bytes: int, cfg: dict) -> dict:
    """Create a NEW low-bitrate H.264 copy of a video under the size limit. The original is only read."""
    rc = cfg["review_copy"]
    exe = tool_path("ffmpeg")
    info = ffprobe_info(src)
    if not exe or not info or not info.get("duration_s"):
        return {"status": "FAIL", "error": "ffmpeg/ffprobe unavailable or video unreadable"}
    dur = info["duration_s"]
    factor = rc["target_fill"]
    for attempt in range(1, 4):
        total_bps = limit_bytes * 8 * factor / dur
        v_bps = int(total_bps - rc["audio_kbps"] * 1000)
        scale = []
        if v_bps < rc["min_full_res_kbps"] * 1000 and (info.get("height") or 0) > rc["fallback_height"]:
            scale = ["-vf", f"scale=-2:{rc['fallback_height']}"]
        if v_bps < 200_000:
            return {"status": "FAIL", "error": f"limit too small for {dur:.1f} s video"}
        cmd = [exe, "-v", "error", "-y", "-i", str(src), "-map", "0:v:0", "-map", "0:a?",
               *scale, "-c:v", "libx264", "-preset", rc["preset"], "-b:v", str(v_bps),
               "-maxrate", str(int(v_bps * 1.3)), "-bufsize", str(int(v_bps * 2)), "-pix_fmt", "yuv420p",
               "-c:a", "aac", "-b:a", f"{rc['audio_kbps']}k", "-map_metadata", "-1",
               "-metadata", "comment=FOX MEDIA REVIEW COPY - NOT ORIGINAL - not valid for technical QC",
               "-movflags", "+faststart", str(dst)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            return {"status": "FAIL", "error": r.stderr[-500:]}
        if dst.stat().st_size <= limit_bytes * 0.97:
            out = ffprobe_info(dst) or {}
            return {"status": "PASS", "attempts": attempt, "video_bitrate_target": v_bps,
                    "scaled": bool(scale), "review_info": out}
        factor *= 0.85
    return {"status": "FAIL", "error": "could not fit under the limit in 3 attempts"}


# ---------------------------------------------------------------- main
def run(args) -> int:
    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    if args.max_mb:
        cfg["max_archive_mb"] = args.max_mb
    if args.oversize:
        cfg["oversize_policy"] = args.oversize
    if args.unknown:
        cfg["scan"]["unknown_policy"] = args.unknown
    policy = cfg["oversize_policy"]
    proj = cfg["projects"].get(args.project)
    if not proj:
        print(f"Unknown project '{args.project}'. Known: {', '.join(cfg['projects'])}"); return 3
    base = Path(args.base or os.environ.get("FOX_MEDIA_ROOT") or cfg.get("base_dir") or HERE.parent.parent)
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
    limit = int(cfg["max_archive_mb"] * MB)
    allow = cfg["secret_scan"].get("allowlist", [])
    allow_unv = cfg["scan"].get("unverified_allowlist", [])
    stage = Path(tempfile.mkdtemp(prefix="fmae_stage_"))

    print(f"{TOOL} v{TOOL_VERSION} | project {proj['prefix']} v{version}{' | STRICT' if args.strict else ''}")
    print(f"Source (read-only): {src}")

    manifest = {
        "tool": TOOL, "tool_version": TOOL_VERSION, "manifest_format": 2,
        "project": proj["name"], "project_key": args.project, "package_version": version,
        "export_date_utc": now.isoformat(timespec="seconds"),
        "source_folder": proj["source"] if not args.source else "(custom --source)",
        "limits": {"max_archive_mb": cfg["max_archive_mb"], "oversize_policy": policy,
                   "unknown_policy": cfg["scan"]["unknown_policy"], "strict": bool(args.strict)},
        "git": None, "scan_class_counts": {}, "verification_counts": {}, "complete_verification": None,
        "archives": [], "files": [], "withheld": [], "derived_files": [], "excluded": [], "warnings": [],
        "errors": [], "security_findings": [], "originals_unchanged": None, "status": None,
    }
    try:
        # 1. snapshot
        groot = find_git_root(src)
        snap = None
        if groot:
            rel_scope = os.path.relpath(src, groot)
            snap = I.git_snapshot(groot, [rel_scope])
            manifest["git"] = {k: snap[k] for k in ("commit", "branch", "branch_head", "clean", "modified", "staged",
                                                    "untracked", "ignored", "tracked_count", "taken_utc")}
            manifest["git"]["scope"] = rel_scope
            if not snap["clean"]:
                manifest["warnings"].append(f"Git scope not clean: modified {len(snap['modified'])}, staged {len(snap['staged'])}, untracked {len(snap['untracked'])}")
        cands, excluded = inventory(src, cfg)
        manifest["excluded"] = excluded
        sig0 = {p: stat_sig(p) for p in cands}
        _hook("after_inventory", src)

        # 2. staging
        files = []
        for p in cands:
            rel = p.relative_to(src).as_posix()
            if not p.exists():
                manifest["errors"].append(f"{rel}: disappeared between inventory and staging"); continue
            sha, n = stage_copy(p, stage / rel)
            if stat_sig(p) != sig0[p] or n != sig0[p][0]:
                manifest["errors"].append(f"{rel}: changed while being staged (size/mtime/inode differ)")
            files.append({"path": rel, "size": n, "sha256": sha})
        _hook("after_stage", src)

        # 3. classify + scan the STAGED copies
        findings, kept = [], []
        for f in files:
            cls, found, note = S.classify_and_scan(stage / f["path"], f["path"], cfg, allow)
            f.update({"scan_class": cls, "verification": S.LEVEL[cls], "scan_note": note})
            findings += found
            if cls == S.UNVERIFIED:
                ok_listed = any(a.get("path") == f["path"] and a.get("sha256") == f["sha256"] for a in allow_unv)
                if ok_listed:
                    manifest["warnings"].append(f"{f['path']}: UNVERIFIED ({note}) - included by reviewed allowlist entry")
                elif cfg["scan"]["unknown_policy"] == "include_with_warning":
                    manifest["warnings"].append(f"{f['path']}: UNVERIFIED ({note}) - included (unknown_policy=include_with_warning)")
                else:
                    excluded.append({**f, "status": "excluded", "reason": f"UNVERIFIED: {note}"})
                    manifest["warnings"].append(f"{f['path']}: UNVERIFIED ({note}) - excluded")
                    continue
            elif cls == S.MEDIA_META_UNCHECKED:
                manifest["warnings"].append(f"{f['path']}: metadata NOT verified ({note}) - included, verification NONE")
            elif cls == S.TEXT_SNIFFED:
                manifest["warnings"].append(f"{f['path']}: unknown extension, strict text, scanned")
            kept.append(f)
        files = kept
        manifest["security_findings"] = findings
        for f in files:
            manifest["scan_class_counts"][f["scan_class"]] = manifest["scan_class_counts"].get(f["scan_class"], 0) + 1
            manifest["verification_counts"][f["verification"]] = manifest["verification_counts"].get(f["verification"], 0) + 1

        # 4. gate
        if findings and cfg["secret_scan"].get("stop_on_finding", True):
            flagged = {x["path"] for x in findings}
            manifest["files"] = [{**f, "status": "blocked" if f["path"] in flagged else "not_exported"} for f in files]
            manifest["status"] = "BLOCKED_SECRET"
            finish(out, manifest)
            print("\nEXPORT STOPPED: potential secret / personal data found. No archives were created.")
            for x in findings:
                loc = f" [{x['location']}]" if x.get("location") else ""
                print(f"  ! {x['path']}:{x['line']}{loc}  rule={x['rule']} ({x['kind']})  value={x['sample']}")
            print(f"Manifest: {out / 'AUDIT_MANIFEST.json'}")
            return EXIT["BLOCKED_SECRET"]

        # 5. pack
        plan, bigs, unassigned, warns = plan_archives(files, proj["archives"], proj["prefix"], cfg)
        manifest["warnings"] += warns
        for u in unassigned:
            manifest["warnings"].append(f"{u['path']} matched no archive rule -> not exported")
        for e in excluded:
            if "secret" in e.get("reason", ""):
                manifest["warnings"].append(f"{e['path']} excluded by secret/private-config name rule (not read)")
        ok = not manifest["errors"]
        file_status, work = {}, out / ".work"
        for a, x in bigs:
            base_name = f"{proj['prefix']}_{a['id']}"
            stem = re.sub(r"[^A-Za-z0-9_\-]+", "_", Path(x["path"]).stem)
            lim_txt = f"{cfg['max_archive_mb']} MB limit"
            if policy in ("own_archive", "split_bytes"):
                plan.append({"archive": f"{base_name}_BIG_{stem}.zip", "group": a["id"],
                             "title": a["title"] + " (large file, separate archive)", "files": [x], "kind": "big"})
                manifest["warnings"].append(f"{x['path']} ({human(x['size'])}) exceeds the {lim_txt} -> own archive"
                                            + (", split into byte chunks" if policy == "split_bytes" else " (archive exceeds the limit)"))
                continue
            info = ffprobe_info(stage / x["path"]) if Path(x["path"]).suffix.lower() in cfg["scan"]["ffprobe_extensions"] else None
            manifest["withheld"].append({"path": x["path"], "size": x["size"], "sha256": x["sha256"], "reason": f"exceeds the {lim_txt}",
                                         "media_info": info, "available": "original kept unchanged in the project folder; can be provided on request"})
            file_status[x["path"]] = ("withheld_oversize", None)
            msg = f"{x['path']} ({human(x['size'])}) exceeds the {lim_txt} -> original withheld (SHA-256 in manifest)"
            if policy == "withhold_review_copy" and Path(x["path"]).suffix.lower() in cfg["review_copy"]["video_extensions"]:
                work.mkdir(exist_ok=True)
                rp = Path(x["path"])
                rel_rc = (rp.parent / f"{rp.stem}_REVIEW-COPY.mp4").as_posix()
                tmp = work / f"{stem}_REVIEW-COPY.mp4"
                res = make_review_copy(stage / x["path"], tmp, limit - 64 * 1024, cfg)
                if res["status"] == "PASS":
                    d = {"path": rel_rc, "size": tmp.stat().st_size, "sha256": sha256_file(tmp),
                         "label": "REVIEW COPY - NOT ORIGINAL - not valid for technical QC (bitrate/resolution reduced)",
                         "derived_from": x["path"], "derived_from_sha256": x["sha256"], "encode": res,
                         "scan_class": S.MEDIA_META_CHECKED, "verification": S.FULL, "scan_note": "created by this tool, metadata stripped"}
                    manifest["derived_files"].append(d)
                    plan.append({"archive": f"{base_name}_REVIEW_{stem}.zip", "group": a["id"],
                                 "title": a["title"] + " (review copy of oversize video)", "files": [d], "kind": "review", "src_path": tmp})
                    msg += f"; review copy {human(d['size'])} added"
                else:
                    msg += f"; review copy NOT made: {res.get('error')}"
            manifest["warnings"].append(msg)

        # 6. write + verify archives (from staged copies)
        for a in plan:
            zp = out / a["archive"]
            src_of = (lambda f, a=a: a["src_path"]) if a["kind"] == "review" else (lambda f: stage / f["path"])
            _hook("before_zip", a["archive"])
            write_zip(zp, a["files"], src_of, cfg)
            ver = verify_zip(zp, a["files"])
            ok &= ver["status"] == "PASS"
            rec = {"archive": a["archive"], "group": a["group"], "title": a["title"], "kind": a["kind"],
                   "delivery": "zip", "present_in_output": True, "size": zp.stat().st_size,
                   "sha256": sha256_file(zp), "file_count": len(a["files"]),
                   "members": [{"path": f["path"], "size": f["size"], "sha256": f["sha256"]} for f in a["files"]],
                   "verification": ver}
            if a["kind"] == "big" and policy == "split_bytes" and rec["size"] > limit:
                src_rec = {"size": rec["size"], "sha256": rec["sha256"], "verification": ver}
                sp = split_and_verify(zp, a["files"], cfg["split_chunk_mb"], src_rec)
                ok &= sp["reassembly_check"]["status"] == "PASS"
                rec = {**{k: rec[k] for k in ("archive", "group", "title", "kind", "file_count", "members")},
                       "delivery": "split", "present_in_output": False, "source_archive": src_rec, **sp}
            manifest["archives"].append(rec)
            for f in a["files"]:
                if a["kind"] == "review":
                    f["archive"] = a["archive"]
                else:
                    file_status[f["path"]] = ("included", a["archive"])
        if work.exists():
            shutil.rmtree(work)
        manifest["files"] = [{**f, "status": file_status.get(f["path"], ("not_exported", None))[0],
                              "archive": file_status.get(f["path"], (None, None))[1]} for f in files]

        # 7. originals unchanged? (content + Git state)
        changed = [f["path"] for f in files if not (src / f["path"]).exists() or sha256_file(src / f["path"]) != f["sha256"]]
        manifest["originals_unchanged"] = not changed and not manifest["errors"]
        if changed:
            ok = False
            manifest["errors"].append(f"source files changed during export (archives hold the scanned staged version): {changed}")
        if groot and snap:
            same, why = I.snapshot_still_current(groot, snap)
            manifest["git"]["still_current_at_end"] = same
            if not same:
                ok = False
                manifest["errors"].append(f"Git snapshot changed during export: {why}")

        # 8. status
        included = [f for f in manifest["files"] if f["status"] == "included"] + manifest["derived_files"]
        manifest["complete_verification"] = all(f["verification"] == S.FULL for f in included)
        if not ok:
            status = "FAIL"
        elif args.strict and (not manifest["complete_verification"] or manifest["warnings"]):
            status = "INCOMPLETE"
        elif manifest["warnings"] or not manifest["complete_verification"]:
            status = "PASS_WITH_WARNINGS"
        else:
            status = "PASS"
        manifest["status"] = status
        finish(out, manifest)
        report(out, manifest)
        return EXIT[status]
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def verify_package(folder: Path) -> int:
    """Fail-closed independent verification, including split-archive reconstruction."""
    folder = Path(folder)
    errs = []
    try:
        folder = folder.resolve(strict=True)
        manifest_path = (folder / "AUDIT_MANIFEST.json").resolve(strict=True)
        if os.path.commonpath((str(folder), str(manifest_path))) != str(folder):
            raise ValueError("manifest path escapes package folder")
        m = json.loads(manifest_path.read_text(encoding="utf-8"))
        if not isinstance(m, dict) or not isinstance(m.get("archives"), list):
            raise ValueError("manifest must be an object with an archives list")
        if not I.verify_manifest_seal(m):
            errs.append("manifest seal mismatch (manifest edited after export)")
        side = (folder / "AUDIT_MANIFEST.sha256").resolve(strict=True) if (folder / "AUDIT_MANIFEST.sha256").exists() else None
        if side is None or os.path.commonpath((str(folder), str(side))) != str(folder) or not side.is_file():
            errs.append("required AUDIT_MANIFEST.sha256 sidecar is missing or unsafe")
        else:
            side_tokens = side.read_text(encoding="ascii").split()
            if not side_tokens or side_tokens[0] != m.get("manifest_sha256"):
                errs.append("AUDIT_MANIFEST.sha256 disagrees with manifest")

        def package_file(name):
            if not isinstance(name, str) or not name or "\\" in name:
                raise ValueError(f"invalid package path: {name!r}")
            pp = PurePosixPath(name)
            if pp.is_absolute() or any(part in ("", ".", "..") for part in pp.parts):
                raise ValueError(f"unsafe package path: {name!r}")
            resolved = folder.joinpath(*pp.parts).resolve(strict=True)
            if os.path.commonpath((str(folder), str(resolved))) != str(folder) or not resolved.is_file():
                raise ValueError(f"package path escapes folder or is not a file: {name!r}")
            return resolved

        for idx, a in enumerate(m["archives"]):
            if not isinstance(a, dict):
                errs.append(f"archive record {idx} is not an object"); continue
            delivery, members = a.get("delivery"), a.get("members")
            if not isinstance(members, list):
                errs.append(f"archive record {idx}: members must be a list"); continue
            valid_members = all(
                isinstance(x, dict) and isinstance(x.get("path"), str)
                and isinstance(x.get("sha256"), str) and re.fullmatch(r"[0-9a-f]{64}", x["sha256"])
                and isinstance(x.get("size"), int) and not isinstance(x.get("size"), bool) and x["size"] >= 0
                for x in members
            )
            if not valid_members:
                errs.append(f"archive record {idx}: malformed member metadata"); continue
            if delivery == "zip":
                try:
                    zp = package_file(a.get("archive"))
                except (ValueError, OSError) as e:
                    errs.append(f"archive record {idx}: {e}"); continue
                expected = a.get("sha256")
                if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
                    errs.append(f"{a.get('archive')}: invalid archive SHA-256 in manifest")
                elif sha256_file(zp) != expected:
                    errs.append(f"{a['archive']}: SHA-256 differs from manifest")
                v = verify_zip(zp, members)
                if v["status"] != "PASS":
                    errs.append(f"{a.get('archive')}: {v['errors']}")
            elif delivery == "split":
                parts, source = a.get("parts"), a.get("source_archive")
                if not isinstance(parts, list) or not parts or not isinstance(source, dict):
                    errs.append(f"split archive record {idx}: missing parts/source_archive metadata"); continue
                expected_sha, expected_size = source.get("sha256"), source.get("size")
                if not isinstance(expected_sha, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_sha) or not isinstance(expected_size, int) or isinstance(expected_size, bool) or expected_size < 0:
                    errs.append(f"split archive record {idx}: invalid source archive size/hash"); continue
                joined_hash, joined_size = hashlib.sha256(), 0
                try:
                    with tempfile.TemporaryDirectory(prefix="fmae-verify-") as td:
                        joined = Path(td) / "reassembled.zip"
                        with open(joined, "wb") as out:
                            for part_index, part in enumerate(parts, 1):
                                if (not isinstance(part, dict) or part.get("index") != part_index
                                        or not isinstance(part.get("size"), int) or isinstance(part.get("size"), bool) or part["size"] < 0
                                        or not isinstance(part.get("sha256"), str)
                                        or not re.fullmatch(r"[0-9a-f]{64}", part["sha256"])):
                                    raise ValueError(f"malformed split part metadata at index {part_index}")
                                pp = package_file(part.get("file"))
                                ph, pn = hashlib.sha256(), 0
                                with open(pp, "rb") as src:
                                    while True:
                                        chunk = src.read(MB)
                                        if not chunk: break
                                        ph.update(chunk); joined_hash.update(chunk); pn += len(chunk); joined_size += len(chunk); out.write(chunk)
                                if pn != part["size"] or ph.hexdigest() != part["sha256"]:
                                    raise ValueError(f"split part {part.get('file')} size/hash mismatch")
                        if joined_size != expected_size or joined_hash.hexdigest() != expected_sha:
                            raise ValueError(f"reassembled {a.get('archive')} size/hash mismatch")
                        v = verify_zip(joined, members)
                        if v["status"] != "PASS":
                            raise ValueError(f"reassembled {a.get('archive')} ZIP/member verification failed: {v['errors']}")
                except (ValueError, OSError) as e:
                    errs.append(str(e))
            else:
                errs.append(f"archive record {idx}: unsupported delivery {delivery!r}")
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError, TypeError) as e:
        errs.append(f"manifest/package verification could not complete safely: {type(e).__name__}: {e}")
    print(f"VERIFY {folder.name}: {'PASS' if not errs else 'FAIL'}")
    for e in errs: print("  -", e)
    return 0 if not errs else 3


def deliverables(m: dict):
    """Rows (name, size, sha256, files, check) of files actually present in the output folder."""
    rows = []
    for a in m["archives"]:
        if a["delivery"] == "zip":
            v = a["verification"]
            rows.append((a["archive"], a["size"], a["sha256"], a["file_count"],
                         f"CRC {v['crc_test']}, SHA-256 {v['sha256_match']}/{v['members_expected']} -> {v['status']}"))
        else:
            rc = a["reassembly_check"]
            for p in a["parts"]:
                rows.append((p["file"], p["size"], p["sha256"], "-", f"part {p['index']}/{len(a['parts'])} of {a['archive']}"))
            rows.append((a["join_file"], None, None, "-", f"join instructions; reassembly check {rc['status']}"))
    return rows


def finish(out: Path, m: dict):
    I.seal_manifest(m)  # manifest_sha256 = SHA-256 of canonical JSON of everything else
    (out / "AUDIT_MANIFEST.json").write_text(json.dumps(m, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    (out / "AUDIT_MANIFEST.sha256").write_text(f"{m['manifest_sha256']}  canonical(AUDIT_MANIFEST.json without manifest_sha256)\n", encoding="utf-8")
    inc = [f for f in m["files"] if f["status"] == "included"]
    L = [f"# AUDIT PACKAGE — {m['project']}", "",
         f"- Tool: {m['tool']} v{m['tool_version']}",
         f"- Package version: {m['package_version']}",
         f"- Export date (UTC): {m['export_date_utc']}",
         f"- Status: **{m['status']}**",
         f"- Files included: {len(inc)} · withheld (oversize): {len(m['withheld'])} · excluded: {len(m['excluded'])} · review copies: {len(m['derived_files'])}",
         f"- Scan classes: " + (", ".join(f"{k} {v}" for k, v in sorted(m["scan_class_counts"].items())) or "-"),
         f"- Verification levels: " + (", ".join(f"{k} {v}" for k, v in sorted(m["verification_counts"].items())) or "-")
         + f" · complete verification: {m['complete_verification']}",
         f"- Originals unchanged after export: {m['originals_unchanged']}",
         f"- Git: " + (f"{m['git']['branch']} @ {m['git']['commit'][:12]}, clean {m['git']['clean']}" if m.get("git") else "source not in a Git repository"),
         f"- Manifest seal (SHA-256 of canonical manifest): `{m['manifest_sha256']}`", "",
         "## Files in this package (deliverables)", "", "| File | Size | Files | SHA-256 | Check |", "|---|---|---|---|---|"]
    for name, size, sha, n, chk in deliverables(m):
        L.append(f"| {name} | {human(size) if size is not None else '-'} | {n} | {'`' + sha + '`' if sha else '-'} | {chk} |")
    L.append("| AUDIT_MANIFEST.json, AUDIT_SUMMARY.md | - | - | - | this report |")
    split = [a for a in m["archives"] if a["delivery"] == "split"]
    if split:
        L += ["", "## Split archives (not delivered as one file)", ""]
        for a in split:
            s, rc = a["source_archive"], a["reassembly_check"]
            L.append(f"- {a['archive']}: {human(s['size'])}, SHA-256 `{s['sha256']}`, {len(a['parts'])} parts; "
                     f"reassembly: size {rc['size_match']}, SHA-256 {rc['sha256_match']}, CRC {rc['zip_crc_test']}, "
                     f"members {rc['members_sha256_match']} -> {rc['status']}. Join: `{a['join_command']}`")
    if m["withheld"]:
        L += ["", "## Withheld originals (over the size limit, NOT in this package)", ""]
        for w in m["withheld"]:
            mi = w.get("media_info") or {}
            L.append(f"- {w['path']} — {human(w['size'])}, SHA-256 `{w['sha256']}`"
                     + (f", {mi.get('duration_s')} s, {mi.get('video', '')}, {round(mi.get('bit_rate', 0) / 1e6, 2)} Mbit/s" if mi else "")
                     + f". {w['available']}.")
    if m["derived_files"]:
        L += ["", "## Review copies (NEW files made by the tool, NOT originals)", ""]
        for d in m["derived_files"]:
            ri = d["encode"].get("review_info", {})
            L.append(f"- {d['path']} in {d.get('archive')} — {human(d['size'])}, SHA-256 `{d['sha256']}`, "
                     f"{ri.get('video', '')}, {round(ri.get('bit_rate', 0) / 1e6, 2)} Mbit/s. "
                     f"Made from {d['derived_from']} (SHA-256 `{d['derived_from_sha256']}`). **{d['label']}**")
    L += ["", "## Files", "", "| Path | Size | SHA-256 | Scan class | Verification | Status | Archive |", "|---|---|---|---|---|---|---|"]
    for f in m["files"]:
        L.append(f"| {f['path']} | {human(f['size'])} | `{f['sha256']}` | {f.get('scan_class', '-')} | {f.get('verification', '-')} | {f['status']} | {f.get('archive') or '–'} |")
    L += ["", "## Errors", ""] + ([f"- {e}" for e in m.get("errors", [])] or ["- none"])
    L += ["", "## Excluded", ""] + ([f"- {e['path']} — {e['reason']}" for e in m["excluded"]] or ["- none"])
    L += ["", "## Security findings", ""] + ([f"- {s['path']}:{s['line']}{' [' + s['location'] + ']' if s.get('location') else ''} — {s['rule']} ({s['kind']})" for s in m["security_findings"]] or ["- none"])
    L += ["", "## Warnings", ""] + ([f"- {w}" for w in m["warnings"]] or ["- none"])
    L += ["", "_Generated automatically. This is an export check by the CEO tool, not an independent audit verdict._", ""]
    (out / "AUDIT_SUMMARY.md").write_text("\n".join(L), encoding="utf-8")


def report(out: Path, m: dict):
    print(f"\nOutput folder: {out}")
    print(f"{'File':52} {'Size':>10} {'Files':>6}  Check")
    for name, size, sha, n, chk in deliverables(m):
        print(f"{name:52} {human(size) if size is not None else '-':>10} {str(n):>6}  {chk}")
    inc = sum(1 for f in m["files"] if f["status"] == "included")
    print(f"\nFiles included: {inc} | withheld: {len(m['withheld'])} | review copies: {len(m['derived_files'])} | "
          f"excluded: {len(m['excluded'])} | originals unchanged: {m['originals_unchanged']}")
    print("Scan classes: " + ", ".join(f"{k} {v}" for k, v in sorted(m["scan_class_counts"].items())))
    print("Warnings:" if m["warnings"] else "Warnings: none")
    for w in m["warnings"]:
        print(f"  - {w}")
    for e in m.get("errors", []):
        print(f"  ERROR: {e}")
    print(f"Complete verification: {m['complete_verification']} | manifest seal {m['manifest_sha256'][:16]}…")
    print(f"Manifest: {out / 'AUDIT_MANIFEST.json'}\nSummary:  {out / 'AUDIT_SUMMARY.md'}\nSTATUS: {m['status']}")



def main(argv=None):
    ap = argparse.ArgumentParser(description=f"{TOOL} v{TOOL_VERSION}")
    ap.add_argument("--project", default="noct", help="project key from config.json (default: noct)")
    ap.add_argument("--config", default=str(HERE / "config.json"))
    ap.add_argument("--base", help="FOX MEDIA root folder (default: $FOX_MEDIA_ROOT, config base_dir, or two levels above this tool)")
    ap.add_argument("--source", help="override project source folder (e.g. a test copy)")
    ap.add_argument("--out", help="output root folder (default: <base>/audit/exports)")
    ap.add_argument("--version", help="package version label (default: from config)")
    ap.add_argument("--max-mb", type=float, help="archive size limit in MB (default: config)")
    ap.add_argument("--oversize", choices=["withhold_review_copy", "withhold", "own_archive", "split_bytes"])
    ap.add_argument("--unknown", choices=["exclude", "include_with_warning"])
    ap.add_argument("--strict", action="store_true", help="anything not fully verified or any warning -> INCOMPLETE")
    ap.add_argument("--verify", metavar="FOLDER", help="re-check a finished export folder and exit")
    a = ap.parse_args(argv)
    if a.verify:
        return verify_package(Path(a.verify))
    return run(a)


if __name__ == "__main__":
    sys.exit(main())
