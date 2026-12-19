#!/usr/bin/env python3
"""FM-AUDIT-EXPORT v1.1 -- one-command audit package builder for FOX MEDIA.

Builds ZIP archives for the independent ChatGPT audit from a project folder
(e.g. the NOCT character package) without touching the originals.

    python3 export.py                  # project "noct", settings from config.json
    python3 export.py --project noct --source /path/to/copy --out /tmp/out

Pipeline:
  inventory -> name-based exclusions (cache/temp/secret-named files)
  -> per-file scan class (text / sniffed text / media metadata / unverified)
  -> secret & personal-data scan (any finding stops the export, nothing written)
  -> pack into archives under the size limit (oversize policy for big files)
  -> verify every ZIP (CRC + SHA-256 of every member against the source)
  -> verify split parts by reassembly -> verify originals unchanged
  -> AUDIT_MANIFEST.json + AUDIT_SUMMARY.md

Standard library only; ffmpeg/ffprobe are used when installed (media metadata
check and review copies) and the tool degrades with warnings when they are not.
Read-only access to the source folder.
Exit codes: 0 PASS, 1 PASS_WITH_WARNINGS, 2 BLOCKED_SECRET, 3 FAIL.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import zipfile
import zlib
from pathlib import Path

TOOL = "FM-AUDIT-EXPORT"
TOOL_VERSION = "1.1.0"
HERE = Path(__file__).resolve().parent
MB = 1024 * 1024

# Scan classes written to the manifest for every candidate file.
TEXT_SCANNED = "TEXT_SCANNED"                  # known text type, full content scanned
TEXT_SNIFFED = "TEXT_SNIFFED"                  # unknown type, valid UTF-8 text, scanned
MEDIA_META_CHECKED = "MEDIA_META_CHECKED"      # media; embedded text metadata scanned
MEDIA_META_UNCHECKED = "MEDIA_META_UNCHECKED"  # media; metadata could not be checked
UNVERIFIED = "UNVERIFIED"                      # unknown binary / nested archive / unreadable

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
    ("gps_coordinates", r"(?i)\b(?:gps|location|latitude|longitude)\b[^\n]{0,20}[-+]?\d{1,3}\.\d{3,}"),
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
def scan_lines(lines, rel: str, allow: list, where: str = "") -> list:
    found = []
    for ln, line in enumerate(lines, 1):
        for name, rx, kind in COMPILED:
            for m in rx.finditer(line):
                val = m.group(m.lastindex) if m.lastindex else m.group(0)
                if name == "hardcoded_credential" and PLACEHOLDER.match(val):
                    continue
                if name == "email_address" and EMAIL_OK.search(val):
                    continue
                if any(a.get("path") == rel and a.get("rule") == name and a.get("line") in (None, ln) for a in allow):
                    continue
                f = {"path": rel, "line": ln, "rule": name, "kind": kind, "sample": mask(val)}
                if where:
                    f["location"] = where
                found.append(f)
    return found


def scan_text_file(p: Path, rel: str, allow: list) -> list:
    """Streamed line-by-line scan: no size limit, constant memory."""
    with open(p, "r", encoding="utf-8", errors="replace", newline=None) as fh:
        return scan_lines((line.rstrip("\n") for line in fh), rel, allow)


def looks_like_text(p: Path, max_bytes: int) -> bool:
    if p.stat().st_size > max_bytes:
        return False
    data = p.read_bytes()
    if b"\x00" in data:
        return False
    try:
        data.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False


def png_text_chunks(p: Path):
    """Return list of (chunk_type, text) for tEXt/zTXt/iTXt/eXIf chunks, or None if not a valid PNG."""
    out = []
    with open(p, "rb") as f:
        if f.read(8) != b"\x89PNG\r\n\x1a\n":
            return None
        while True:
            head = f.read(8)
            if len(head) < 8:
                return None  # truncated: no IEND
            length, ctype = struct.unpack(">I4s", head)
            ctype = ctype.decode("latin-1")
            if ctype in ("tEXt", "zTXt", "iTXt", "eXIf"):
                data = f.read(length)
                try:
                    if ctype == "tEXt":
                        out.append((ctype, data.replace(b"\x00", b": ").decode("latin-1")))
                    elif ctype == "zTXt":
                        key, _, rest = data.partition(b"\x00")
                        out.append((ctype, key.decode("latin-1") + ": " + zlib.decompress(rest[1:]).decode("latin-1")))
                    elif ctype == "iTXt":
                        key, _, rest = data.partition(b"\x00")
                        comp_flag, rest = rest[0], rest[2:]
                        _lang, _, rest = rest.partition(b"\x00")
                        _tkey, _, txt = rest.partition(b"\x00")
                        txt = zlib.decompress(txt) if comp_flag else txt
                        out.append((ctype, key.decode("latin-1") + ": " + txt.decode("utf-8", "replace")))
                    else:  # raw EXIF block inside PNG: scan printable strings
                        out.append((ctype, "\n".join(s.decode("ascii") for s in re.findall(rb"[\x20-\x7e]{4,}", data))))
                except Exception:
                    out.append((ctype, "<undecodable chunk>"))
                f.read(4)  # CRC
            else:
                f.seek(length + 4, 1)
            if ctype == "IEND":
                return out


def ffprobe_tags(p: Path):
    """Return list of 'key: value' strings from container/stream tags, or None if ffprobe unavailable/failed."""
    exe = tool_path("ffprobe")
    if not exe:
        return None
    try:
        r = subprocess.run([exe, "-v", "error", "-show_entries", "format_tags:stream_tags:format=format_name",
                            "-of", "json", str(p)], capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            return None
        js = json.loads(r.stdout or "{}")
    except Exception:
        return None
    vals = []
    for k, v in (js.get("format", {}).get("tags") or {}).items():
        vals.append(f"{k}: {v}")
    for s in js.get("streams", []):
        for k, v in (s.get("tags") or {}).items():
            vals.append(f"{k}: {v}")
    return vals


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


def classify_and_scan(p: Path, rel: str, sha: str, cfg: dict, allow: list):
    """Return (scan_class, findings, note)."""
    sc = cfg["scan"]
    ext = p.suffix.lower()
    if ext in cfg["text_extensions"]:
        return TEXT_SCANNED, scan_text_file(p, rel, allow), "full content scanned"
    if ext in sc["nested_archive_extensions"]:
        return UNVERIFIED, [], "nested archive: contents not inspected"
    if ext == ".png":
        chunks = png_text_chunks(p)
        if chunks is None:
            return UNVERIFIED, [], "not a valid/complete PNG"
        found = []
        for ctype, text in chunks:
            found += scan_lines(text.splitlines(), rel, allow, where=f"PNG {ctype} chunk")
        return MEDIA_META_CHECKED, found, f"PNG text chunks scanned ({len(chunks)})"
    if ext in sc["ffprobe_extensions"]:
        tags = ffprobe_tags(p)
        if tags is None:
            return MEDIA_META_UNCHECKED, [], "ffprobe unavailable or failed: metadata not verified"
        return MEDIA_META_CHECKED, scan_lines(tags, rel, allow, where="container/stream tags"), f"container/stream tags scanned ({len(tags)})"
    if ext in sc["meta_unchecked_extensions"]:
        return MEDIA_META_UNCHECKED, [], "no free stdlib checker for this format (EXIF/GPS): metadata not verified"
    if looks_like_text(p, int(sc["sniff_max_mb"] * MB)):
        return TEXT_SNIFFED, scan_text_file(p, rel, allow), "unknown extension, UTF-8 text: content scanned"
    return UNVERIFIED, [], "unknown binary type: content not inspected"


# ---------------------------------------------------------------- packing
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
    """Reopen archive, CRC-test all members, re-hash every member vs expected SHA-256."""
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

    print(f"{TOOL} v{TOOL_VERSION} | project {proj['prefix']} v{version}")
    print(f"Source (read-only): {src}")

    # 1. inventory + name-based exclusions
    cands, excluded = inventory(src, cfg)
    # 2. hash + classify + scan every candidate (before anything is written)
    files, findings, warnings = [], [], []
    for p in cands:
        rel = p.relative_to(src).as_posix()
        sha = sha256_file(p)
        cls, found, note = classify_and_scan(p, rel, sha, cfg, allow)
        rec = {"path": rel, "size": p.stat().st_size, "sha256": sha, "scan_class": cls, "scan_note": note}
        findings += found
        if cls == UNVERIFIED:
            ok_listed = any(a.get("path") == rel and a.get("sha256") == sha for a in allow_unv)
            if ok_listed:
                warnings.append(f"{rel}: UNVERIFIED ({note}) - included by reviewed allowlist entry")
            elif cfg["scan"]["unknown_policy"] == "include_with_warning":
                warnings.append(f"{rel}: UNVERIFIED ({note}) - included because unknown_policy=include_with_warning")
            else:
                excluded.append({**rec, "status": "excluded", "reason": f"UNVERIFIED: {note} (unknown_policy=exclude)"})
                warnings.append(f"{rel}: UNVERIFIED ({note}) - excluded")
                continue
        elif cls == MEDIA_META_UNCHECKED:
            warnings.append(f"{rel}: metadata not verified ({note}) - included")
        elif cls == TEXT_SNIFFED:
            warnings.append(f"{rel}: unknown extension, detected as text and scanned")
        files.append(rec)
    flagged = sorted({f["path"] for f in findings})

    manifest = {
        "tool": TOOL, "tool_version": TOOL_VERSION,
        "project": proj["name"], "project_key": args.project, "package_version": version,
        "export_date_utc": now.isoformat(timespec="seconds"),
        "source_folder": proj["source"] if not args.source else "(custom --source)",
        "limits": {"max_archive_mb": cfg["max_archive_mb"], "oversize_policy": policy,
                   "unknown_policy": cfg["scan"]["unknown_policy"]},
        "scan_class_counts": {}, "archives": [], "files": [], "withheld": [], "derived_files": [],
        "excluded": excluded, "warnings": warnings, "security_findings": findings,
        "originals_unchanged": None, "status": None,
    }
    for f in files:
        manifest["scan_class_counts"][f["scan_class"]] = manifest["scan_class_counts"].get(f["scan_class"], 0) + 1

    if findings and cfg["secret_scan"].get("stop_on_finding", True):
        manifest["status"] = "BLOCKED_SECRET"
        for f in files:
            manifest["files"].append({**f, "status": "blocked" if f["path"] in flagged else "not_exported"})
        finish(out, manifest)
        print("\nEXPORT STOPPED: potential secret / personal data found. No archives were created.")
        for f in findings:
            loc = f" [{f['location']}]" if f.get("location") else ""
            print(f"  ! {f['path']}:{f['line']}{loc}  rule={f['rule']} ({f['kind']})  value={f['sample']}")
        print("Fix or remove the value in the source (owner decision), or add a reviewed allowlist entry in config.json.")
        print(f"Manifest: {out / 'AUDIT_MANIFEST.json'}")
        return 2

    # 3. plan archives
    plan, bigs, unassigned, warns = plan_archives(files, proj["archives"], proj["prefix"], cfg)
    manifest["warnings"] += warns
    for u in unassigned:
        manifest["warnings"].append(f"{u['path']} matched no archive rule -> not exported")
    for e in excluded:
        if "secret" in e.get("reason", ""):
            manifest["warnings"].append(f"{e['path']} excluded by secret/private-config name rule (not read)")

    ok = True
    file_status = {}
    work = out / ".work"

    # 4a. oversize files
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
        # withhold / withhold_review_copy: original is not packed
        info = ffprobe_info(src / x["path"]) if Path(x["path"]).suffix.lower() in cfg["scan"]["ffprobe_extensions"] else None
        wh = {"path": x["path"], "size": x["size"], "sha256": x["sha256"], "reason": f"exceeds the {lim_txt}",
              "media_info": info, "available": "original kept unchanged in the project folder; can be provided on request"}
        manifest["withheld"].append(wh)
        file_status[x["path"]] = ("withheld_oversize", None)
        msg = f"{x['path']} ({human(x['size'])}) exceeds the {lim_txt} -> original withheld (SHA-256 in manifest)"
        is_video = Path(x["path"]).suffix.lower() in cfg["review_copy"]["video_extensions"]
        if policy == "withhold_review_copy" and is_video:
            work.mkdir(exist_ok=True)
            rp = Path(x["path"])
            rel_rc = (rp.parent / f"{rp.stem}_REVIEW-COPY.mp4").as_posix()
            tmp = work / f"{stem}_REVIEW-COPY.mp4"
            res = make_review_copy(src / x["path"], tmp, limit - 64 * 1024, cfg)
            if res["status"] == "PASS":
                d = {"path": rel_rc, "size": tmp.stat().st_size, "sha256": sha256_file(tmp),
                     "label": "REVIEW COPY - NOT ORIGINAL - not valid for technical QC (bitrate/resolution reduced)",
                     "derived_from": x["path"], "derived_from_sha256": x["sha256"], "encode": res,
                     "scan_class": MEDIA_META_CHECKED, "scan_note": "created by this tool, metadata stripped"}
                manifest["derived_files"].append(d)
                plan.append({"archive": f"{base_name}_REVIEW_{stem}.zip", "group": a["id"],
                             "title": a["title"] + " (review copy of oversize video)", "files": [d],
                             "kind": "review", "src_path": tmp})
                msg += f"; review copy {human(d['size'])} added"
            else:
                msg += f"; review copy FAILED: {res.get('error')}"
        manifest["warnings"].append(msg)

    # 4b. write + verify archives
    for a in plan:
        zp = out / a["archive"]
        src_of = (lambda f, a=a: a["src_path"]) if a["kind"] == "review" else (lambda f: src / f["path"])
        write_zip(zp, a["files"], src_of, cfg)
        ver = verify_zip(zp, a["files"])
        ok &= ver["status"] == "PASS"
        rec = {"archive": a["archive"], "group": a["group"], "title": a["title"], "kind": a["kind"],
               "delivery": "zip", "present_in_output": True, "size": zp.stat().st_size,
               "sha256": sha256_file(zp), "file_count": len(a["files"]), "verification": ver}
        if a["kind"] == "big" and policy == "split_bytes" and rec["size"] > limit:
            src_rec = {"size": rec["size"], "sha256": rec["sha256"], "verification": ver}
            sp = split_and_verify(zp, a["files"], cfg["split_chunk_mb"], src_rec)
            ok &= sp["reassembly_check"]["status"] == "PASS"
            rec = {"archive": a["archive"], "group": a["group"], "title": a["title"], "kind": a["kind"],
                   "delivery": "split", "present_in_output": False, "file_count": len(a["files"]),
                   "source_archive": src_rec, **sp}
        manifest["archives"].append(rec)
        if a["kind"] != "review":
            for f in a["files"]:
                file_status[f["path"]] = ("included", a["archive"])
        else:
            for f in a["files"]:
                f["archive"] = a["archive"]
    if work.exists():
        shutil.rmtree(work)  # our own temporary review copies (already inside ZIPs)

    for f in files:
        st, arc = file_status.get(f["path"], ("not_exported", None))
        manifest["files"].append({**f, "status": st, "archive": arc})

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
    (out / "AUDIT_MANIFEST.json").write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    inc = [f for f in m["files"] if f["status"] == "included"]
    L = [f"# AUDIT PACKAGE — {m['project']}", "",
         f"- Tool: {m['tool']} v{m['tool_version']}",
         f"- Package version: {m['package_version']}",
         f"- Export date (UTC): {m['export_date_utc']}",
         f"- Status: **{m['status']}**",
         f"- Files included: {len(inc)} · withheld (oversize): {len(m['withheld'])} · excluded: {len(m['excluded'])} · review copies: {len(m['derived_files'])}",
         f"- Scan classes: " + (", ".join(f"{k} {v}" for k, v in sorted(m["scan_class_counts"].items())) or "-"),
         f"- Originals unchanged after export: {m['originals_unchanged']}", "",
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
    L += ["", "## Files", "", "| Path | Size | SHA-256 | Scan class | Status | Archive |", "|---|---|---|---|---|---|"]
    for f in m["files"]:
        L.append(f"| {f['path']} | {human(f['size'])} | `{f['sha256']}` | {f.get('scan_class', '-')} | {f['status']} | {f.get('archive') or '–'} |")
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
    ap.add_argument("--oversize", choices=["withhold_review_copy", "withhold", "own_archive", "split_bytes"],
                    help="policy for files larger than the limit (default: config)")
    ap.add_argument("--unknown", choices=["exclude", "include_with_warning"], help="policy for UNVERIFIED files (default: config)")
    return run(ap.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
