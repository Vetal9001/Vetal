"""FM-AUDIT-EXPORT v1.2.1 — security scanning and file classification.

Every candidate file gets exactly one scan class and one verification level:

  scan class            verification   meaning
  TEXT_SCANNED          FULL           strict UTF-8 / UTF-16(BOM) text, every line scanned
  TEXT_SNIFFED          FULL           unknown extension, but strict text -> scanned
  MEDIA_META_CHECKED    FULL           container parsed with bounds/CRC checks, all text metadata scanned
  MEDIA_META_UNCHECKED  NONE           media type without a checker here (or ffprobe missing)
  UNVERIFIED            NONE           malformed, truncated, bomb, invalid encoding, macros, nested archive ...

Nothing that is not FULL can make an export PASS.  Values of findings are never stored, only masked.
Only the Python standard library is used; ffprobe is optional (absence -> NONE, never PASS).
"""
from __future__ import annotations

import io
import json
import re
import shutil
import struct
import subprocess
import zipfile
import zlib
from pathlib import Path, PurePosixPath

TEXT_SCANNED = "TEXT_SCANNED"
TEXT_SNIFFED = "TEXT_SNIFFED"
MEDIA_META_CHECKED = "MEDIA_META_CHECKED"
MEDIA_META_UNCHECKED = "MEDIA_META_UNCHECKED"
UNVERIFIED = "UNVERIFIED"
FULL, NONE = "FULL", "NONE"
LEVEL = {TEXT_SCANNED: FULL, TEXT_SNIFFED: FULL, MEDIA_META_CHECKED: FULL, MEDIA_META_UNCHECKED: NONE, UNVERIFIED: NONE}

MB = 1024 * 1024

# ---------------------------------------------------------------- rules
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
PLACEHOLDER = re.compile(r"(?i)^(?:x{4,}|\*{3,}|<[^>]+>|\$\{?[A-Z_]+\}?|changeme|example|your[_\-]?\w*|dummy|placeholder|redacted|none|null|test(?:ing)?)$")
EMAIL_OK = re.compile(r"(?i)@(?:example\.(?:com|org|net)|anthropic\.com|users\.noreply\.github\.com)$")
COMPILED = [(n, re.compile(p), "secret") for n, p in SECRET_RULES] + [(n, re.compile(p), "personal_data") for n, p in PII_RULES]

# ---------------------------------------------------------------- limits
DEFAULT_LIMITS = {
    "png_max_chunk_bytes": 64 * MB,       # any single chunk
    "meta_max_decompressed_bytes": 1 * MB,  # per compressed text chunk / per XML part read
    "meta_max_total_bytes": 8 * MB,       # all metadata text of one file
    "ooxml_max_members": 2000,
    "ooxml_max_uncompressed_bytes": 200 * MB,
    "ooxml_max_ratio": 200,               # uncompressed / compressed per member
    "sniff_max_bytes": 20 * MB,
}


def mask(value: str) -> str:
    return (value[:3] + "***") if len(value) > 6 else "***"


class Malformed(Exception):
    """Structure could not be parsed safely -> UNVERIFIED."""


# ---------------------------------------------------------------- line scanning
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


def strict_decode(data: bytes) -> tuple[str | None, str]:
    """Lossless decoding only. Returns (text or None, encoding note)."""
    if data.startswith(b"\xef\xbb\xbf"):
        try:
            return data[3:].decode("utf-8"), "utf-8-sig"
        except UnicodeDecodeError as e:
            return None, f"invalid UTF-8 at byte {e.start + 3}"
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return data.decode("utf-16"), "utf-16"
        except UnicodeDecodeError as e:
            return None, f"invalid UTF-16 at byte {e.start}"
    if b"\x00" in data:
        return None, "NUL bytes in text without UTF-16 BOM"
    try:
        return data.decode("utf-8"), "utf-8"
    except UnicodeDecodeError as e:
        return None, f"invalid UTF-8 at byte {e.start}"


def scan_bytes_as_text(data: bytes, rel: str, allow: list, where: str = ""):
    """Strict decode + scan. If decoding fails, the raw bytes are still scanned through a
    lossless 1:1 byte mapping (latin-1) so ASCII secrets cannot hide behind a bad byte,
    but the result is reported as not decodable (caller -> UNVERIFIED)."""
    text, enc = strict_decode(data)
    if text is None:
        return False, enc, scan_lines(data.decode("latin-1").splitlines(), rel, allow, where=(where + " raw-bytes").strip())
    return True, enc, scan_lines(text.splitlines(), rel, allow, where=where)


# ---------------------------------------------------------------- EXIF (TIFF) parser
EXIF_TEXT_TAGS = {0x010E: "ImageDescription", 0x010F: "Make", 0x0110: "Model", 0x0131: "Software",
                  0x013B: "Artist", 0x8298: "Copyright", 0x9286: "UserComment", 0xA430: "CameraOwnerName",
                  0xA431: "BodySerialNumber", 0x9C9B: "XPTitle", 0x9C9C: "XPComment", 0x9C9D: "XPAuthor",
                  0x9C9E: "XPKeywords", 0x9C9F: "XPSubject"}
TYPE_SIZE = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8, 11: 4, 12: 8}


def parse_exif(tiff: bytes) -> dict:
    """Bounds-checked TIFF/EXIF walk. Returns {"texts": [(tag, str)], "gps_entries": int}."""
    if len(tiff) < 8:
        raise Malformed("EXIF too short")
    bo = tiff[:2]
    if bo == b"II":
        e = "<"
    elif bo == b"MM":
        e = ">"
    else:
        raise Malformed("bad EXIF byte order")
    if struct.unpack(e + "H", tiff[2:4])[0] != 42:
        raise Malformed("bad TIFF magic")
    out = {"texts": [], "gps_entries": 0}
    seen = set()
    todo = [(struct.unpack(e + "I", tiff[4:8])[0], "IFD0")]
    while todo:
        off, kind = todo.pop()
        if off in seen or len(seen) > 64:
            continue
        seen.add(off)
        if off + 2 > len(tiff):
            raise Malformed(f"{kind} offset out of bounds")
        n = struct.unpack(e + "H", tiff[off:off + 2])[0]
        if n > 1000 or off + 2 + n * 12 + 4 > len(tiff):
            raise Malformed(f"{kind} entry table out of bounds")
        if kind == "GPS":
            out["gps_entries"] += n
        for i in range(n):
            p = off + 2 + i * 12
            tag, typ, cnt = struct.unpack(e + "HHI", tiff[p:p + 8])
            size = TYPE_SIZE.get(typ, 0) * cnt
            if size <= 4:
                raw = tiff[p + 8:p + 8 + size]
            else:
                voff = struct.unpack(e + "I", tiff[p + 8:p + 12])[0]
                if voff + size > len(tiff):
                    raise Malformed(f"{kind} tag {tag:#06x} value out of bounds")
                raw = tiff[voff:voff + size]
            if tag == 0x8769 and typ == 4:
                todo.append((struct.unpack(e + "I", tiff[p + 8:p + 12])[0], "EXIF"))
            elif tag == 0x8825 and typ == 4:
                todo.append((struct.unpack(e + "I", tiff[p + 8:p + 12])[0], "GPS"))
            elif tag in EXIF_TEXT_TAGS and raw:
                try:
                    if tag >= 0x9C9B:  # XP* tags: UTF-16LE
                        txt = raw.decode("utf-16-le", "strict")
                    elif tag == 0x9286:  # UserComment: 8-byte charset header
                        if len(raw) < 8:
                            raise Malformed("EXIF UserComment charset header is truncated")
                        txt = raw[8:].decode("utf-16" if raw[:8].startswith(b"UNICODE") else "latin-1", "strict")
                    else:
                        txt = raw.decode("latin-1")
                except UnicodeDecodeError as e:
                    raise Malformed(f"EXIF text tag {tag:#06x} has invalid encoding: {e}")
                out["texts"].append((EXIF_TEXT_TAGS[tag], txt.strip("\x00 ")))
        nxt = struct.unpack(e + "I", tiff[off + 2 + n * 12:off + 6 + n * 12])[0]
        if nxt and kind == "IFD0":
            todo.append((nxt, "IFD1"))
    return out


def exif_findings(tiff: bytes, rel: str, allow: list, where: str) -> list:
    ex = parse_exif(tiff)
    found = []
    if ex["gps_entries"]:
        found.append({"path": rel, "line": 0, "rule": "exif_gps_location", "kind": "personal_data",
                      "sample": f"{ex['gps_entries']} GPS tags", "location": where})
    for tag, txt in ex["texts"]:
        found += scan_lines(txt.splitlines(), rel, allow, where=f"{where} {tag}")
    return found


# ---------------------------------------------------------------- PNG
def _bounded_inflate(data: bytes, limit: int) -> bytes:
    d = zlib.decompressobj()
    try:
        out = d.decompress(data, limit + 1)
    except zlib.error as e:
        raise Malformed(f"bad zlib stream: {e}")
    if len(out) > limit or d.unconsumed_tail:
        raise Malformed(f"decompressed metadata exceeds {limit} bytes (possible decompression bomb)")
    if not d.eof:
        raise Malformed("truncated zlib stream")
    if d.unused_data:
        raise Malformed("trailing bytes after compressed metadata stream")
    return out


def check_png(data: bytes, rel: str, allow: list, lim: dict) -> list:
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise Malformed("not a PNG signature")
    pos, first, total_meta, found, seen_idat = 8, True, 0, [], False
    while True:
        if pos + 8 > len(data):
            raise Malformed("truncated PNG: chunk header missing (no IEND)")
        length, ctype = struct.unpack(">I4s", data[pos:pos + 8])
        if length > lim["png_max_chunk_bytes"] or length > 0x7FFFFFFF:
            raise Malformed(f"chunk length {length} over limit")
        if not re.fullmatch(rb"[A-Za-z]{4}", ctype):
            raise Malformed(f"invalid chunk type {ctype!r}")
        end = pos + 12 + length
        if end > len(data):
            raise Malformed(f"chunk {ctype.decode()} runs past end of file")
        body = data[pos + 8:pos + 8 + length]
        crc = struct.unpack(">I", data[pos + 8 + length:end])[0]
        if zlib.crc32(ctype + body) & 0xFFFFFFFF != crc:
            raise Malformed(f"CRC mismatch in chunk {ctype.decode()}")
        t = ctype.decode()
        if t == "IHDR" and (not first or length != 13):
            raise Malformed(f"IHDR must be the first chunk and exactly 13 bytes (got {length})")
        if t == "IEND" and length != 0:
            raise Malformed(f"IEND length must be 0 bytes, got {length}")
        if first and t != "IHDR":
            raise Malformed("first chunk is not IHDR")
        first = False
        text = None
        if t == "IDAT" and length > 0:
            seen_idat = True
        if t == "tEXt":
            k, _, v = body.partition(b"\x00")
            text = k.decode("latin-1") + ": " + v.decode("latin-1")
        elif t == "zTXt":
            k, _, rest = body.partition(b"\x00")
            if not rest or rest[0] != 0:
                raise Malformed("zTXt: unknown compression method")
            text = k.decode("latin-1") + ": " + _bounded_inflate(rest[1:], lim["meta_max_decompressed_bytes"]).decode("latin-1")
        elif t == "iTXt":
            k, _, rest = body.partition(b"\x00")
            if len(rest) < 2:
                raise Malformed("iTXt too short")
            flag, method, rest = rest[0], rest[1], rest[2:]
            _lang, _, rest = rest.partition(b"\x00")
            _tkey, _, txt = rest.partition(b"\x00")
            if flag:
                if method != 0:
                    raise Malformed("iTXt: unknown compression method")
                txt = _bounded_inflate(txt, lim["meta_max_decompressed_bytes"])
            try:
                text = k.decode("latin-1") + ": " + txt.decode("utf-8")
            except UnicodeDecodeError:
                raise Malformed("iTXt text is not valid UTF-8")
        elif t == "eXIf":
            found += exif_findings(body, rel, allow, "PNG eXIf")
        if text is not None:
            total_meta += len(text)
            if total_meta > lim["meta_max_total_bytes"]:
                raise Malformed("total PNG text metadata over limit")
            found += scan_lines(text.splitlines(), rel, allow, where=f"PNG {t} chunk")
        pos = end
        if t == "IEND":
            if not seen_idat:
                raise Malformed("PNG has no non-empty IDAT image data")
            if pos != len(data):
                raise Malformed(f"{len(data) - pos} bytes of trailing data after IEND")
            return found


# ---------------------------------------------------------------- JPEG
def check_jpeg(data: bytes, rel: str, allow: list, lim: dict) -> list:
    if not data.startswith(b"\xff\xd8"):
        raise Malformed("not a JPEG (no SOI)")
    pos, found, total = 2, [], 0
    while True:
        if pos + 4 > len(data):
            raise Malformed("truncated JPEG before SOS/EOI")
        if data[pos] != 0xFF:
            raise Malformed(f"expected marker at {pos}")
        marker = data[pos + 1]
        if marker == 0xFF:  # fill byte
            pos += 1
            continue
        if marker == 0xD9:  # EOI before SOS is not a complete JPEG image
            raise Malformed("JPEG EOI encountered before start-of-scan (SOS)")
        if 0xD0 <= marker <= 0xD7 or marker == 0x01:
            pos += 2
            continue
        seglen = struct.unpack(">H", data[pos + 2:pos + 4])[0]
        if seglen < 2 or pos + 2 + seglen > len(data):
            raise Malformed(f"segment {marker:#04x} length out of bounds")
        seg = data[pos + 4:pos + 2 + seglen]
        if marker == 0xE1 and seg.startswith(b"Exif\x00\x00"):
            found += exif_findings(seg[6:], rel, allow, "JPEG APP1 EXIF")
        elif marker == 0xE1 and seg.startswith(b"http://ns.adobe.com/xap/1.0/\x00"):
            xmp = seg[29:]
            total += len(xmp)
            ok, enc, f = scan_bytes_as_text(xmp, rel, allow, "JPEG XMP")
            if not ok:
                raise Malformed(f"XMP not decodable ({enc})")
            found += f
        elif marker == 0xFE:
            total += len(seg)
            found += scan_lines(seg.decode("latin-1").splitlines(), rel, allow, where="JPEG COM")
        elif 0xE2 <= marker <= 0xEF or marker == 0xE0:
            # other APPn: scan printable strings so no text metadata passes unseen
            strs = [s.decode("ascii") for s in re.findall(rb"[\x20-\x7e]{6,}", seg)]
            found += scan_lines(strs, rel, allow, where=f"JPEG APP{marker - 0xE0}")
        if total > lim["meta_max_total_bytes"]:
            raise Malformed("JPEG metadata over limit")
        if marker == 0xDA:  # SOS: entropy-coded data follows, metadata section finished
            if data[-2:] != b"\xff\xd9":
                raise Malformed("JPEG has no EOI at exact end of file (truncated or trailing data)")
            return found
        pos += 2 + seglen


# ---------------------------------------------------------------- WEBP (RIFF)
def check_webp(data: bytes, rel: str, allow: list, lim: dict) -> list:
    if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        raise Malformed("not a RIFF/WEBP file")
    riff_size = struct.unpack("<I", data[4:8])[0]
    if riff_size + 8 != len(data):
        raise Malformed(f"RIFF size {riff_size + 8} != file size {len(data)}")
    pos, found, seen_img = 12, [], False
    while pos < len(data):
        if pos + 8 > len(data):
            raise Malformed("truncated WEBP chunk header")
        fourcc, size = data[pos:pos + 4], struct.unpack("<I", data[pos + 4:pos + 8])[0]
        end = pos + 8 + size + (size & 1)
        if end > len(data):
            raise Malformed(f"chunk {fourcc!r} including padding runs past end of file")
        if size & 1 and data[end - 1] != 0:
            raise Malformed(f"chunk {fourcc!r} has a non-zero padding byte")
        body = data[pos + 8:pos + 8 + size]
        if fourcc == b"EXIF":
            tiff = body[6:] if body.startswith(b"Exif\x00\x00") else body
            found += exif_findings(tiff, rel, allow, "WEBP EXIF")
        elif fourcc == b"XMP ":
            ok, enc, f = scan_bytes_as_text(body, rel, allow, "WEBP XMP")
            if not ok:
                raise Malformed(f"XMP not decodable ({enc})")
            found += f
        elif fourcc in (b"VP8 ", b"VP8L", b"VP8X", b"ANIM", b"ANMF", b"ICCP", b"ALPH"):
            seen_img = seen_img or fourcc in (b"VP8 ", b"VP8L", b"ANMF")
        else:
            raise Malformed(f"unknown WEBP chunk {fourcc!r}")
        pos = end
    if not seen_img:
        raise Malformed("WEBP has no image chunk")
    return found


# ---------------------------------------------------------------- OOXML (xlsx/docx/pptx)
OOXML_TEXT = re.compile(r"\.(xml|rels|vml)$", re.I)


def check_ooxml(data: bytes, rel: str, allow: list, lim: dict) -> list:
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as e:
        raise Malformed(f"not a valid OOXML zip: {e}")
    infos = z.infolist()
    names = [i.filename for i in infos]
    if len(infos) > lim["ooxml_max_members"]:
        raise Malformed("too many members")
    if len(names) != len(set(names)):
        raise Malformed("duplicate member names")
    if "[Content_Types].xml" not in names:
        raise Malformed("no [Content_Types].xml (not OOXML)")
    total, found = 0, []
    for i in infos:
        pp = PurePosixPath(i.filename)
        if i.filename.startswith("/") or ".." in pp.parts or "\\" in i.filename:
            raise Malformed(f"unsafe member path {i.filename!r}")
        if i.flag_bits & 0x1:
            raise Malformed("encrypted member")
        total += i.file_size
        if total > lim["ooxml_max_uncompressed_bytes"]:
            raise Malformed("uncompressed size over limit (possible zip bomb)")
        if i.compress_size and i.file_size / max(i.compress_size, 1) > lim["ooxml_max_ratio"] and i.file_size > MB:
            raise Malformed(f"compression ratio of {i.filename} over limit (possible zip bomb)")
        low = i.filename.lower()
        if low.endswith(("vbaproject.bin", ".bin")) or "/activex/" in low:
            raise Malformed(f"macro/binary part {i.filename}: content not inspected")
        if "externallink" in low or "/embeddings/" in low:
            raise Malformed(f"external link / embedded object {i.filename}: not inspected")
        if OOXML_TEXT.search(i.filename):
            if i.file_size > lim["meta_max_decompressed_bytes"] * 50:
                raise Malformed(f"XML part {i.filename} too large to scan")
            raw = z.read(i.filename)
            ok, enc, f = scan_bytes_as_text(raw, rel, allow, f"OOXML {i.filename}")
            if not ok:
                raise Malformed(f"{i.filename} not decodable ({enc})")
            found += f
            if low == "docprops/core.xml":
                txt = raw.decode("utf-8", "strict")
                for tag in ("dc:creator", "cp:lastModifiedBy"):
                    m = re.search(rf"<{tag}[^>]*>([^<]+)</{tag}>", txt)
                    if m and m.group(1).strip():
                        found.append({"path": rel, "line": 0, "rule": "office_author_metadata", "kind": "personal_data",
                                      "sample": mask(m.group(1).strip()), "location": f"OOXML {tag}"})
        elif low.startswith(("xl/media/", "word/media/", "ppt/media/", "docprops/thumbnail")):
            sub = z.read(i.filename)
            ext = pp.suffix.lower()
            checker = {".png": check_png, ".jpg": check_jpeg, ".jpeg": check_jpeg, ".webp": check_webp}.get(ext)
            if not checker:
                raise Malformed(f"embedded media {i.filename}: no checker")
            found += checker(sub, rel, allow, lim)
        else:
            raise Malformed(f"unexpected OOXML part {i.filename}: not inspected")
    return found


# ---------------------------------------------------------------- ffprobe
def ffprobe_tags(p: Path):
    exe = shutil.which("ffprobe")
    if not exe:
        return None
    try:
        r = subprocess.run([exe, "-v", "error", "-show_entries", "format_tags:stream_tags", "-of", "json", str(p)],
                           capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            return None
        js = json.loads(r.stdout or "{}")
    except Exception:
        return None
    vals = [f"{k}: {v}" for k, v in (js.get("format", {}).get("tags") or {}).items()]
    for s in js.get("streams", []):
        vals += [f"{k}: {v}" for k, v in (s.get("tags") or {}).items()]
    return vals


# ---------------------------------------------------------------- dispatcher
DEFAULT_SCAN = {
    "ooxml_extensions": [".xlsx", ".xlsm", ".docx", ".pptx"],
    "nested_archive_extensions": [".zip", ".gz", ".tgz", ".7z", ".rar", ".tar", ".bz2", ".xz"],
    "ffprobe_extensions": [".mp4", ".mov", ".m4a", ".mp3", ".flac", ".wav", ".mkv", ".webm", ".ogg", ".aac"],
    "meta_unchecked_extensions": [".gif", ".tif", ".tiff", ".heic", ".heif", ".bmp", ".avif"],
}


def classify_and_scan(p: Path, rel: str, cfg: dict, allow: list):
    """Classify and scan ONE file (normally the staged copy). Returns (scan_class, findings, note)."""
    sc = {**DEFAULT_SCAN, **cfg.get("scan", {})}   # v1.1 configs lack some keys -> built-in defaults
    lim = {**DEFAULT_LIMITS, **sc.get("limits", {})}
    ext = p.suffix.lower()
    try:
        if ext in cfg["text_extensions"]:
            ok, enc, found = scan_bytes_as_text(p.read_bytes(), rel, allow)
            if not ok:
                return UNVERIFIED, found, f"text file not losslessly decodable ({enc}); raw bytes scanned"
            return TEXT_SCANNED, found, f"full content scanned ({enc})"
        if ext in sc["ooxml_extensions"]:
            return MEDIA_META_CHECKED, check_ooxml(p.read_bytes(), rel, allow, lim), "OOXML parts parsed and scanned"
        if ext in sc["nested_archive_extensions"]:
            return UNVERIFIED, [], "nested archive: contents not inspected"
        if ext == ".png":
            return MEDIA_META_CHECKED, check_png(p.read_bytes(), rel, allow, lim), "PNG chunks CRC/bounds checked, text/EXIF scanned"
        if ext in (".jpg", ".jpeg"):
            return MEDIA_META_CHECKED, check_jpeg(p.read_bytes(), rel, allow, lim), "JPEG segments bounds checked, EXIF/GPS/XMP/COM scanned"
        if ext == ".webp":
            return MEDIA_META_CHECKED, check_webp(p.read_bytes(), rel, allow, lim), "WEBP chunks bounds checked, EXIF/GPS/XMP scanned"
        if ext in sc["ffprobe_extensions"]:
            tags = ffprobe_tags(p)
            if tags is None:
                return MEDIA_META_UNCHECKED, [], "ffprobe unavailable or failed: metadata NOT verified"
            return MEDIA_META_CHECKED, scan_lines(tags, rel, allow, where="container/stream tags"), f"container/stream tags scanned ({len(tags)})"
        if ext in sc["meta_unchecked_extensions"]:
            return MEDIA_META_UNCHECKED, [], "no checker for this format here: metadata NOT verified"
        size = p.stat().st_size
        if size <= lim["sniff_max_bytes"]:
            data = p.read_bytes()
            text, enc = strict_decode(data)
            if text is not None:
                return TEXT_SNIFFED, scan_lines(text.splitlines(), rel, allow), f"unknown extension, strict {enc} text: scanned"
        return UNVERIFIED, [], "unknown binary type: content not inspected"
    except Malformed as e:
        return UNVERIFIED, [], f"malformed: {e}"
