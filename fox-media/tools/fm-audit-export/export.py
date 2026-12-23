#!/usr/bin/env python3
"""FM-AUDIT-EXPORT v1.2 -- one-command audit package builder for FOX MEDIA.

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
--verify: 0 / 1 only with a matching --expected-manifest-sha256 (authenticated); 5 = intact but UNAUTHENTICATED
(no digest given); 3 = integrity or digest FAIL; 4 = intact but status not acceptable.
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
import traceback
import tempfile
import zipfile
from collections import Counter
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fmae_scan as S  # noqa: E402
import fmae_integrity as I  # noqa: E402
import fmae_fs as FS  # noqa: E402

TOOL = "FM-AUDIT-EXPORT"
TOOL_VERSION = "1.3.0-R1.3.1"
MB = 1024 * 1024
EXIT = {"PASS": 0, "PASS_WITH_WARNINGS": 1, "BLOCKED_SECRET": 2, "FAIL": 3, "INCOMPLETE": 4}
EXIT_UNAUTHENTICATED = 5  # --verify only: integrity intact, but no out-of-band manifest digest was checked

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


# ---------------------------------------------------------------- inventory (from the filesystem snapshot)
def no_read_rule(cfg: dict):
    globs = cfg["exclude"]["secret_file_globs"]
    return lambda rel, name: bool(name_matches(name, globs))


def classify_entries(snap: dict, cfg: dict):
    """Split snapshot entries into export candidates and excluded entries (with reason)."""
    ex = cfg["exclude"]
    cands, excluded = [], []
    for rel, e in sorted(snap["entries"].items()):
        parts = rel.split("/")
        name = parts[-1]
        cache_dir = next((d for d in parts[:-1] if d in ex["dirs"]), None)
        if e["type"] == "dir":
            continue
        base = {"path": rel, "size": e["size"], "sha256": e.get("sha256"), "status": "excluded"}
        if cache_dir:
            excluded.append({**base, "reason": "cache/temp directory: " + cache_dir})
        elif e["type"] == "symlink":
            excluded.append({**base, "sha256": None, "reason": "symlink (not followed)"})
        elif e["type"] == "other":
            excluded.append({**base, "sha256": None, "reason": "special file (fifo/socket/device) - not read"})
        elif name_matches(name, ex["secret_file_globs"]):
            hit = name_matches(name, ex["secret_file_globs"])
            excluded.append({**base, "sha256": None, "reason": f"secret/private-config file name ({hit}) - not read"})
        elif name_matches(name, ex["temp_globs"]):
            excluded.append({**base, "reason": f"temp/cache file ({name_matches(name, ex['temp_globs'])})"})
        else:
            cands.append(rel)
    return cands, excluded


def snapshot_record(snap: dict) -> dict:
    ents = [{"path": k, "type": v["type"], "size": v["size"], "mtime_ns": v["mtime_ns"], "sha256": v.get("sha256"),
             **({"target": v["target"]} if v["type"] == "symlink" else {})} for k, v in sorted(snap["entries"].items())]
    return {"count": snap["count"], "taken_utc": snap["taken_utc"], "fs_type": snap.get("fs_type"),
            "inode_identity_used": snap.get("inode_stable"),
            "digest": I.sha256_bytes(I.canonical_json(snap["entries"])), "entries": ents}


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
    return {"parts": parts, "reassembly_check": chk, "join_file": join.name, "join_sha256": sha256_file(join),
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
        "tool": TOOL, "tool_version": TOOL_VERSION, "manifest_format": 3,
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
        no_read = no_read_rule(cfg)
        try:
            snap0 = FS.fs_snapshot(src, no_read=no_read)
        except FS.RaceError as ex:  # R1.3: real rclone mount showed this; a controlled FAIL, never a crash (exit 1 = PASS_WITH_WARNINGS)
            manifest["errors"].append(f"source changing while the start snapshot was taken: {ex}")
            manifest["fs_snapshot"] = {"start": None}
            manifest["status"] = "FAIL"
            finish(out, manifest)
            report(out, manifest)
            return EXIT["FAIL"]
        manifest["fs_snapshot"] = {"start": snapshot_record(snap0)}
        cands, excluded = classify_entries(snap0, cfg)
        manifest["excluded"] = excluded
        _hook("after_inventory", src)

        # 2. staging: open every candidate via directory fds with O_NOFOLLOW, check (dev, inode, size, mtime)
        #    against the snapshot, copy + hash in one pass; the hash must equal the snapshot hash.
        files = []
        rfd, rst = FS.open_root(src)
        try:
            stable = snap0["inode_stable"]
            if stable and (rst.st_dev, rst.st_ino) != (snap0["root_dev"], snap0["root_ino"]):
                manifest["errors"].append("source root folder replaced after the snapshot")
                cands = []
            for rel in cands:
                e0 = snap0["entries"][rel]
                want = FS.ident(e0, stable)
                try:
                    fd = FS.open_nofollow(rfd, rel)
                except FS.RaceError as ex:
                    manifest["errors"].append(f"{rel}: missing or replaced between snapshot and staging ({ex})"); continue
                try:
                    if FS.ident(FS.sig(os.fstat(fd)), stable) != want:
                        manifest["errors"].append(f"{rel}: changed between snapshot and staging (size/mtime/inode differ)"); continue
                    dst = stage / rel
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    with open(dst, "wb") as fo:
                        sha, n = FS.hash_fd(fd, fo)
                    if sha != e0["sha256"] or n != e0["size"] or FS.ident(FS.sig(os.fstat(fd)), stable) != want:
                        manifest["errors"].append(f"{rel}: changed while being staged (content differs from snapshot)"); continue
                finally:
                    os.close(fd)
                files.append({"path": rel, "size": n, "sha256": sha})
        finally:
            os.close(rfd)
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
            elif cls in (S.MEDIA_META_UNCHECKED, S.MEDIA_META_PARTIAL):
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
                    rc_cls, rc_found, rc_note = S.classify_and_scan(tmp, rel_rc, cfg, allow)
                    d = {"path": rel_rc, "size": tmp.stat().st_size, "sha256": sha256_file(tmp),
                         "label": "REVIEW COPY - NOT ORIGINAL - not valid for technical QC (bitrate/resolution reduced)",
                         "derived_from": x["path"], "derived_from_sha256": x["sha256"], "encode": res,
                         "scan_class": rc_cls, "verification": S.LEVEL[rc_cls], "scan_note": "created by this tool; " + rc_note}
                    if rc_found:
                        ok = False
                        manifest["errors"].append(f"review copy {rel_rc}: unexpected metadata finding {[x['rule'] for x in rc_found]}")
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

        # 7. source unchanged? Full second snapshot (every entry, incl. excluded/ignored) + Git state
        try:
            snap1 = FS.fs_snapshot(src, no_read=no_read)
        except FS.RaceError as ex:  # R1.3: changing while the end snapshot is taken = changed during export -> FAIL
            snap1 = None
            ok = False
            manifest["errors"].append(f"source changed during export (end snapshot could not be completed: {ex})")
            manifest["fs_snapshot"]["end"] = None
            manifest["fs_snapshot"]["diff"] = None
            manifest["originals_unchanged"] = False
        if snap1 is not None:
            d = FS.diff_snapshots(snap0, snap1)
            manifest["fs_snapshot"]["end"] = {k: v for k, v in snapshot_record(snap1).items() if k != "entries"}
            manifest["fs_snapshot"]["diff"] = d
            manifest["originals_unchanged"] = not d["changed"] and not manifest["errors"]
        if snap1 is not None and d["changed"]:
            ok = False
            manifest["errors"].append("source changed during export (archives hold the scanned staged version): "
                                      + "; ".join(f"{k} {d[k]}" for k in ("added", "deleted", "modified", "renamed", "type_changed") if d[k]))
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


SIDECAR = "AUDIT_MANIFEST.sha256"
MANIFEST_SEAL_LABEL = "canonical(AUDIT_MANIFEST.json without manifest_sha256)"
STATUSES = set(EXIT)
ACCEPTABLE = {"PASS", "PASS_WITH_WARNINGS"}


HEX64 = re.compile(r"[0-9a-f]{64}")


def _package_file(folder: Path, name) -> Path:
    """Resolve a manifest-named file inside the package folder; refuse traversal and symlink escapes (1.2.1)."""
    if not isinstance(name, str) or not name or "\\" in name:
        raise ValueError(f"invalid package path: {name!r}")
    pp = PurePosixPath(name)
    if pp.is_absolute() or any(part in ("", ".", "..") for part in pp.parts):
        raise ValueError(f"unsafe package path: {name!r}")
    p = folder.joinpath(*pp.parts)
    if p.is_symlink():
        raise ValueError(f"package path is a symlink: {name!r}")
    resolved = p.resolve(strict=True)
    if os.path.commonpath((str(folder), str(resolved))) != str(folder) or not resolved.is_file():
        raise ValueError(f"package path escapes folder or is not a file: {name!r}")
    return resolved


def _valid_members(members) -> bool:
    return isinstance(members, list) and all(
        isinstance(x, dict) and isinstance(x.get("path"), str) and isinstance(x.get("sha256"), str)
        and HEX64.fullmatch(x["sha256"]) and isinstance(x.get("size"), int) and not isinstance(x.get("size"), bool)
        and x["size"] >= 0 for x in members)


def verify_package(folder: Path, out=print, expected_manifest_sha256: str | None = None) -> int:
    try:
        return _verify_package(folder, out, expected_manifest_sha256)
    except (OSError, UnicodeError, ValueError, TypeError, KeyError, AttributeError) as e:  # fail closed
        out(f"VERIFY {Path(folder).name}\n  INTEGRITY: FAIL\n  - verification could not complete safely: {type(e).__name__}: {e}")
        return 3


def _verify_package(folder: Path, out=print, expected_manifest_sha256: str | None = None) -> int:
    """Independent re-check of a finished package folder.

    INTEGRITY  = the folder is exactly what the sealed manifest describes (seal, sidecar, summary hash,
                 every ZIP / split part / reassembled archive, member hashes, no unmanifested files,
                 internally consistent counts and status).
    ACCEPTANCE = what the manifest itself says about the export (status, complete verification).
    Integrity PASS is NOT audit acceptance: only the independent auditor and the owner accept a package.
    Exit: 0 integrity PASS + status PASS + complete | 1 integrity PASS + PASS_WITH_WARNINGS or incomplete
          | 3 integrity FAIL | 4 integrity PASS but the package is not acceptable (FAIL/BLOCKED/INCOMPLETE).
    """
    folder = Path(folder).resolve(strict=True)
    errs, notes = [], []
    mp = folder / "AUDIT_MANIFEST.json"
    if mp.is_symlink() or (folder / SIDECAR).is_symlink():
        out(f"VERIFY {folder.name}\n  INTEGRITY: FAIL\n  - manifest or sidecar is a symlink")
        return 3
    try:
        m = json.loads(mp.read_text(encoding="utf-8"))
        if not isinstance(m, dict) or not isinstance(m.get("archives"), list) or not isinstance(m.get("files"), list):
            raise ValueError("manifest must be an object with archives and files lists")
    except (OSError, ValueError) as e:
        out(f"VERIFY {folder.name}\n  INTEGRITY: FAIL\n  - manifest unreadable: {e}")
        return 3
    # --- seal + sidecar + summary
    if not I.verify_manifest_seal(m):
        errs.append("manifest seal mismatch (manifest edited after export)")
    external_digest_ok = False
    if expected_manifest_sha256 is not None:
        if not isinstance(expected_manifest_sha256, str) or not HEX64.fullmatch(expected_manifest_sha256):
            errs.append("expected out-of-band manifest SHA-256 is malformed")
        elif expected_manifest_sha256 != m.get("manifest_sha256") or expected_manifest_sha256 != I.manifest_digest(m):
            errs.append("out-of-band manifest SHA-256 mismatch (package may have been replaced or rewritten)")
        else:
            external_digest_ok = True
    side = folder / SIDECAR
    if not side.is_file():
        errs.append(f"{SIDECAR} missing (required)")
    else:
        rows = {}
        for line in side.read_text(encoding="utf-8").splitlines():
            h, _, label = line.partition("  ")
            rows[label.strip()] = h.strip()
        if rows.get(MANIFEST_SEAL_LABEL) != m.get("manifest_sha256") or rows.get(MANIFEST_SEAL_LABEL) != I.manifest_digest(m):
            errs.append(f"{SIDECAR}: manifest seal line missing or different")
        sm = folder / "AUDIT_SUMMARY.md"
        if not sm.is_file() or rows.get("AUDIT_SUMMARY.md") != sha256_file(sm):
            errs.append(f"{SIDECAR}: AUDIT_SUMMARY.md missing or changed")
    if m.get("manifest_format") != 3 or m.get("tool") != TOOL:
        errs.append(f"unsupported manifest (tool {m.get('tool')}, format {m.get('manifest_format')}); this verifier needs format 3")
        out(f"VERIFY {folder.name}\n  INTEGRITY: FAIL"); [out("  - " + e) for e in errs]
        return 3
    # --- internal consistency
    status = m.get("status")
    if status not in STATUSES:
        errs.append(f"unknown status {status!r}")
    files = m.get("files", [])
    included = {f["path"]: f for f in files if f.get("status") == "included"}
    derived = {d["path"]: d for d in m.get("derived_files", [])}
    in_archives = {}
    for idx, a in enumerate(m.get("archives", [])):
        if not isinstance(a, dict) or not _valid_members(a.get("members")):
            errs.append(f"archive record {idx}: malformed record or member metadata"); continue
        if a.get("file_count") != len(a.get("members", [])):
            errs.append(f"{a.get('archive')}: file_count {a.get('file_count')} != {len(a.get('members', []))} members")
        for mem in a.get("members", []):
            if mem["path"] in in_archives:
                errs.append(f"{mem['path']} listed in two archives")
            in_archives[mem["path"]] = (a["archive"], mem)
            ref = included.get(mem["path"]) or derived.get(mem["path"])
            if not ref:
                errs.append(f"{a['archive']}: member {mem['path']} is not an included file of the manifest")
            elif (ref["sha256"], ref["size"]) != (mem["sha256"], mem["size"]):
                errs.append(f"{mem['path']}: member hash/size differs from the file record")
    for path, f in included.items():
        if path not in in_archives or in_archives[path][0] != f.get("archive"):
            errs.append(f"included file {path} is not in its archive {f.get('archive')}")
    counts = {}
    for f in included.values():
        counts[f["verification"]] = counts.get(f["verification"], 0) + 1
    complete = all(f["verification"] == "FULL" for f in list(included.values()) + list(derived.values()))
    if m.get("complete_verification") != complete:
        errs.append(f"complete_verification {m.get('complete_verification')} does not match the file records ({complete})")
    if m.get("errors") and status != "FAIL":
        errs.append(f"status {status} although the manifest lists errors")
    if status == "PASS" and (not complete or m.get("warnings")):
        errs.append("status PASS although verification is incomplete or warnings exist")
    if status == "BLOCKED_SECRET" and m.get("archives"):
        errs.append("BLOCKED_SECRET package contains archives")
    # --- archives, split parts (reassembled), unmanifested files
    expected = {"AUDIT_MANIFEST.json", SIDECAR, "AUDIT_SUMMARY.md"}
    for a in m.get("archives", []):
        if not isinstance(a, dict) or not _valid_members(a.get("members")):
            continue  # already reported above
        if a["delivery"] == "zip":
            expected.add(a["archive"])
            try:
                zp = _package_file(folder, a["archive"])
            except (ValueError, OSError) as e:
                errs.append(f"archive {a.get('archive')!r}: {e}"); continue
            if not (isinstance(a.get("sha256"), str) and HEX64.fullmatch(a["sha256"])):
                errs.append(f"{a['archive']}: invalid archive SHA-256 in manifest")
            elif sha256_file(zp) != a["sha256"]:
                errs.append(f"{a['archive']}: SHA-256 differs from manifest")
            v = verify_zip(zp, a["members"])
            if v["status"] != "PASS":
                errs.append(f"{a['archive']}: {v['errors']}")
        elif a["delivery"] == "split":
            expected.add(a["join_file"])
            try:
                jf = _package_file(folder, a["join_file"])
                if sha256_file(jf) != a.get("join_sha256"):
                    errs.append(f"{a['join_file']} changed")
            except (ValueError, OSError) as e:
                errs.append(f"{a.get('join_file')!r} missing or unsafe: {e}")
            src = a.get("source_archive")
            if (not isinstance(a.get("parts"), list) or not a["parts"] or not isinstance(src, dict)
                    or not (isinstance(src.get("sha256"), str) and HEX64.fullmatch(src["sha256"]))
                    or not isinstance(src.get("size"), int) or isinstance(src.get("size"), bool)):
                errs.append(f"{a['archive']}: malformed split metadata"); continue
            idx = [p["index"] for p in a["parts"]]
            if idx != list(range(1, len(idx) + 1)):
                errs.append(f"{a['archive']}: split part indexes {idx} not 1..n")
            tmpd = Path(tempfile.mkdtemp(prefix="fmae_verify_"))
            try:
                joined, h, broken = tmpd / a["archive"], hashlib.sha256(), False
                with open(joined, "wb") as fo:
                    for p in a["parts"]:
                        expected.add(p["file"])
                        try:
                            pp = _package_file(folder, p["file"])
                        except (ValueError, OSError) as e:
                            errs.append(f"split part {p.get('file')!r} missing or unsafe: {e}"); broken = True; continue
                        data = pp.read_bytes()
                        if hashlib.sha256(data).hexdigest() != p["sha256"] or len(data) != p["size"]:
                            errs.append(f"split part {p['file']} changed"); broken = True
                        h.update(data); fo.write(data)
                src = a["source_archive"]
                if h.hexdigest() != src["sha256"] or joined.stat().st_size != src["size"]:
                    errs.append(f"{a['archive']}: reassembled archive does not match the recorded source archive"); broken = True
                if not broken:
                    v = verify_zip(joined, a["members"])
                    if v["status"] != "PASS":
                        errs.append(f"{a['archive']} (reassembled): {v['errors']}")
            finally:
                shutil.rmtree(tmpd, ignore_errors=True)
        else:
            errs.append(f"{a.get('archive')}: unknown delivery {a.get('delivery')!r}")
    present = {p.relative_to(folder).as_posix() + ("/" if p.is_dir() and not p.is_symlink() else "") for p in folder.rglob("*")}
    extra = sorted(present - expected)
    if extra:
        errs.append(f"unmanifested files in package folder: {extra}")
    integrity = not errs
    acceptable = integrity and status in ACCEPTABLE and not m.get("errors")
    out(f"VERIFY {folder.name}")
    out(f"  INTEGRITY: {'PASS' if integrity else 'FAIL'}")
    for e in errs:
        out("  - " + e)
    out(f"  PACKAGE STATUS (from manifest): {status} | complete verification: {m.get('complete_verification')} | "
        f"verification levels: {counts}")
    if expected_manifest_sha256 is None:
        out("  EXTERNAL AUTHENTICITY: UNAUTHENTICATED (no --expected-manifest-sha256 given; a consistently rewritten "
            "package would pass the integrity checks above)")
    else:
        out(f"  EXTERNAL AUTHENTICITY: {'PASS (manifest digest equals the out-of-band value)' if external_digest_ok else 'FAIL'}")
    out(f"  ELIGIBLE FOR AUDIT REVIEW: {'YES' if acceptable else 'NO'}"
        + ("" if acceptable else f" (status {status}{', errors in manifest' if m.get('errors') else ''})"))
    out("  Note: integrity verification is not audit acceptance; acceptance = independent auditor verdict + owner decision.")
    if not integrity:
        out("  RESULT: FAIL (exit 3)")
        return 3
    if not acceptable:
        out("  RESULT: NOT ACCEPTABLE (exit 4)")
        return 4
    if expected_manifest_sha256 is None:
        # Never an authenticated PASS: exit 0/1 are reserved for packages whose digest matched an out-of-band value.
        out(f"  RESULT: INTACT BUT UNAUTHENTICATED (exit {EXIT_UNAUTHENTICATED}) - NOT an authenticated PASS")
        return EXIT_UNAUTHENTICATED
    rc = 0 if status == "PASS" and complete else 1
    out(f"  RESULT: AUTHENTICATED {'PASS' if rc == 0 else 'PASS_WITH_WARNINGS'} (exit {rc})")
    return rc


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
    (out / SIDECAR).write_text(f"{m['manifest_sha256']}  {MANIFEST_SEAL_LABEL}\n"
                               f"{sha256_file(out / 'AUDIT_SUMMARY.md')}  AUDIT_SUMMARY.md\n", encoding="utf-8")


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
    ap.add_argument("--expected-manifest-sha256", help="out-of-band manifest SHA-256 copied from a trusted owner channel; strengthens --verify against whole-package replacement")
    a = ap.parse_args(argv)
    if a.expected_manifest_sha256 and not a.verify:
        ap.error("--expected-manifest-sha256 requires --verify")
    try:
        if a.verify:
            return verify_package(Path(a.verify), expected_manifest_sha256=a.expected_manifest_sha256)
        return run(a)
    except Exception:  # R1.3: an unhandled crash must not exit 1 (= PASS_WITH_WARNINGS / authenticated pass with warnings)
        traceback.print_exc()
        print(f"\nCRASHED: unexpected error, nothing may be trusted. Exit {EXIT['FAIL']} (FAIL).", file=sys.stderr)
        return EXIT["FAIL"]


if __name__ == "__main__":
    sys.exit(main())
