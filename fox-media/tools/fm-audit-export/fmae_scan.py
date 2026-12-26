"""FM-AUDIT-EXPORT 1.3 — security scanning and file classification.

Every candidate file gets exactly one scan class and one verification level:

  scan class            verification   meaning
  TEXT_SCANNED          FULL           strict UTF-8 / UTF-16(BOM) text, every line scanned
  TEXT_SNIFFED          FULL           unknown extension, but strict text -> scanned
  MEDIA_META_CHECKED    FULL           container parsed with bounds/CRC checks, EVERY metadata section inspected
  MEDIA_META_PARTIAL    NONE           parsed, but at least one metadata section was not inspected (listed in note)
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

import fmae_detect as D
from pathlib import Path, PurePosixPath

TEXT_SCANNED = "TEXT_SCANNED"
TEXT_SNIFFED = "TEXT_SNIFFED"
MEDIA_META_CHECKED = "MEDIA_META_CHECKED"
MEDIA_META_PARTIAL = "MEDIA_META_PARTIAL"
MEDIA_META_UNCHECKED = "MEDIA_META_UNCHECKED"
UNVERIFIED = "UNVERIFIED"
FULL, NONE = "FULL", "NONE"
LEVEL = {TEXT_SCANNED: FULL, TEXT_SNIFFED: FULL, MEDIA_META_CHECKED: FULL, MEDIA_META_PARTIAL: NONE,
         MEDIA_META_UNCHECKED: NONE, UNVERIFIED: NONE}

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
    # R1.3 additions (known token formats)
    ("gitlab_token", r"\bglpat-[A-Za-z0-9_\-]{20,}\b"),
    ("npm_token", r"\bnpm_[A-Za-z0-9]{36}\b"),
    ("pypi_token", r"\bpypi-AgEIcHlwaS5vcmc[A-Za-z0-9_\-]{50,}"),
    ("huggingface_token", r"\bhf_[A-Za-z0-9]{34,}\b"),
    ("sendgrid_key", r"\bSG\.[A-Za-z0-9_\-]{22}\.[A-Za-z0-9_\-]{43}\b"),
    ("twilio_key", r"\bSK[0-9a-f]{32}\b"),
    ("azure_storage_key", r"(?i)\bAccountKey=[A-Za-z0-9+/]{80,}={0,2}"),
    ("netrc_password", r"(?i)^\s*machine\s+\S+\s+login\s+\S+\s+password\s+\S+"),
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
DETECTORS_ENABLED = True  # second, independent layer (fmae_detect); off only for corpus comparisons

# ---------------------------------------------------------------- limits
DEFAULT_LIMITS = {
    "png_max_chunk_bytes": 64 * MB,       # any single chunk
    "meta_max_decompressed_bytes": 1 * MB,  # per compressed text chunk / per XML part read
    "meta_max_total_bytes": 8 * MB,       # all metadata text of one file
    "ooxml_max_members": 2000,
    "ooxml_max_uncompressed_bytes": 200 * MB,
    "ooxml_max_ratio": 200,               # uncompressed / compressed per member
    "sniff_max_bytes": 20 * MB,
    "icc_max_bytes": 4 * MB,              # decompressed ICC profile
    "bmff_max_box_bytes": 64 * MB,        # any MP4 box except mdat / any WAV chunk except data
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
                f = {"path": rel, "line": ln, "rule": name, "kind": kind, "sample": mask(val), "layer": "regex"}
                if where:
                    f["location"] = where
                found.append(f)
        if DETECTORS_ENABLED:
            for name, kind, val in D.detect_line(line):
                if any(a.get("path") == rel and a.get("rule") == name and a.get("line") in (None, ln) for a in allow):
                    continue
                f = {"path": rel, "line": ln, "rule": name, "kind": kind, "sample": mask(val), "layer": "independent"}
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


# ---------------------------------------------------------------- inspection context
class Ctx:
    """Collects metadata sections that exist in a file but were NOT inspected. Any entry -> NONE."""

    def __init__(self):
        self.uninspected: list[str] = []

    def skip(self, what: str):
        if what not in self.uninspected:
            self.uninspected.append(what)


def printable_runs(b: bytes, minlen: int = 4) -> list[str]:
    return [s.decode("ascii") for s in re.findall(rb"[\x20-\x7e]{%d,}" % minlen, b)]


def _need(cond: bool, msg: str):
    if not cond:
        raise Malformed(msg)


# ---------------------------------------------------------------- bounded zlib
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
        raise Malformed(f"{len(d.unused_data)} bytes of unused data after the zlib stream")
    return out


# ---------------------------------------------------------------- ICC profiles
ICC_NUMERIC = {b"XYZ ", b"curv", b"para", b"sf32", b"mft1", b"mft2", b"mAB ", b"mBA ", b"chrm", b"sig ", b"dtim",
               b"meas", b"view", b"uf32", b"ui08", b"ui16", b"ui32", b"ui64", b"vcgt", b"cicp", b"mpet", b"clro"}


def check_icc(prof: bytes, rel: str, allow: list, lim: dict, ctx: Ctx, where: str) -> list:
    _need(len(prof) >= 132, f"{where}: ICC profile too short")
    _need(struct.unpack(">I", prof[:4])[0] == len(prof), f"{where}: ICC size field != data size")
    _need(prof[36:40] == b"acsp", f"{where}: ICC signature missing")
    n = struct.unpack(">I", prof[128:132])[0]
    _need(n <= 500 and 132 + 12 * n <= len(prof), f"{where}: ICC tag table out of bounds")
    texts = []
    for i in range(n):
        sig, off, sz = struct.unpack(">4sII", prof[132 + 12 * i:144 + 12 * i])
        _need(sz >= 8 and off + sz <= len(prof), f"{where}: ICC tag {sig!r} out of bounds")
        body = prof[off:off + sz]
        t = body[:4]
        if t == b"desc":
            _need(sz >= 12, f"{where}: ICC desc too short")
            cnt = struct.unpack(">I", body[8:12])[0]
            _need(12 + cnt + 8 <= sz, f"{where}: ICC desc ascii out of bounds")
            texts.append(body[12:12 + cnt].rstrip(b"\x00").decode("latin-1"))
            u = 12 + cnt
            ucnt = struct.unpack(">I", body[u + 4:u + 8])[0]
            _need(u + 8 + 2 * ucnt <= sz, f"{where}: ICC desc unicode out of bounds")
            if ucnt:
                try:
                    texts.append(body[u + 8:u + 8 + 2 * ucnt].decode("utf-16-be").rstrip("\x00"))
                except UnicodeDecodeError:
                    raise Malformed(f"{where}: ICC desc unicode not valid UTF-16")
        elif t == b"text":
            texts.append(body[8:].rstrip(b"\x00").decode("latin-1"))
        elif t == b"mluc":
            _need(sz >= 16, f"{where}: ICC mluc too short")
            nrec, rsz = struct.unpack(">II", body[8:16])
            _need(rsz == 12 and 16 + nrec * 12 <= sz, f"{where}: ICC mluc records out of bounds")
            for k in range(nrec):
                ln, o = struct.unpack(">II", body[16 + 12 * k + 4:16 + 12 * k + 12])
                _need(o + ln <= sz and ln % 2 == 0, f"{where}: ICC mluc string out of bounds")
                try:
                    texts.append(body[o:o + ln].decode("utf-16-be"))
                except UnicodeDecodeError:
                    raise Malformed(f"{where}: ICC mluc string not valid UTF-16")
        elif t in (b"clrt", b"ncl2"):
            texts += printable_runs(body[8:], 1)
        elif t not in ICC_NUMERIC:
            ctx.skip(f"{where} ICC tag type {t!r}")
    return scan_lines([x for s in texts for x in s.splitlines()], rel, allow, where=f"{where} ICC")


# ---------------------------------------------------------------- CBOR (RFC 8949), bounded
def check_cbor(b: bytes, rel: str, allow: list, where: str) -> list:
    texts, state = [], {"items": 0}

    def item(pos: int, depth: int) -> int:
        _need(depth <= 64, f"{where}: CBOR nested too deep")
        state["items"] += 1
        _need(state["items"] <= 200_000, f"{where}: too many CBOR items")
        _need(pos < len(b), f"{where}: CBOR truncated")
        ib = b[pos]; mt, ai = ib >> 5, ib & 31; pos += 1

        def arg(pos):
            if ai < 24:
                return ai, pos
            if ai in (24, 25, 26, 27):
                k = 1 << (ai - 24)
                _need(pos + k <= len(b), f"{where}: CBOR truncated")
                return int.from_bytes(b[pos:pos + k], "big"), pos + k
            if ai == 31 and mt in (2, 3, 4, 5, 7):
                return None, pos
            raise Malformed(f"{where}: CBOR reserved additional info {ai}")

        if mt == 7:
            if ai == 31:
                raise Malformed(f"{where}: unexpected CBOR break")
            _, pos = arg(pos)
            return pos
        n, pos = arg(pos)
        if mt in (0, 1):
            return pos
        if mt in (2, 3):
            chunks = []
            if n is None:
                while True:
                    _need(pos < len(b), f"{where}: CBOR indefinite string truncated")
                    if b[pos] == 0xFF:
                        pos += 1; break
                    _need(b[pos] >> 5 == mt and b[pos] & 31 != 31, f"{where}: bad CBOR string chunk")
                    sub_ai = b[pos] & 31
                    ln, p2 = (sub_ai, pos + 1) if sub_ai < 24 else (int.from_bytes(b[pos + 1:pos + 1 + (1 << (sub_ai - 24))], "big"), pos + 1 + (1 << (sub_ai - 24)))
                    _need(p2 + ln <= len(b), f"{where}: CBOR string out of bounds")
                    chunks.append(b[p2:p2 + ln]); pos = p2 + ln
            else:
                _need(pos + n <= len(b), f"{where}: CBOR string out of bounds")
                chunks.append(b[pos:pos + n]); pos += n
            raw = b"".join(chunks)
            if mt == 3:
                try:
                    texts.append(raw.decode("utf-8"))
                except UnicodeDecodeError:
                    raise Malformed(f"{where}: CBOR text string not valid UTF-8")
            else:
                texts.extend(printable_runs(raw))  # hashes, DER certificates, signatures: names in DER are plain text
            return pos
        if mt == 6:
            return item(pos, depth + 1)
        count = None if n is None else (n if mt == 4 else 2 * n)
        if count is None:
            while True:
                _need(pos < len(b), f"{where}: CBOR indefinite container truncated")
                if b[pos] == 0xFF:
                    return pos + 1
                pos = item(pos, depth + 1)
        _need(count <= len(b), f"{where}: CBOR container count larger than data")
        for _ in range(count):
            pos = item(pos, depth + 1)
        return pos

    end = item(0, 0)
    _need(end == len(b), f"{where}: {len(b) - end} bytes after the CBOR item")
    return scan_lines([x for s in texts for x in s.splitlines()], rel, allow, where=f"{where} CBOR")


# ---------------------------------------------------------------- JUMBF / C2PA (ISO 19566-5)
def check_jumbf(data: bytes, rel: str, allow: list, lim: dict, ctx: Ctx, where: str, depth: int = 0) -> list:
    _need(depth <= 32, f"{where}: JUMBF nested too deep")
    pos, found = 0, []
    while pos < len(data):
        _need(pos + 8 <= len(data), f"{where}: JUMBF box header truncated")
        lbox, tbox = struct.unpack(">I4s", data[pos:pos + 8]); h = 8
        if lbox == 1:
            _need(pos + 16 <= len(data), f"{where}: JUMBF XLBox truncated")
            lbox = struct.unpack(">Q", data[pos + 8:pos + 16])[0]; h = 16
        elif lbox == 0:
            lbox = len(data) - pos
        _need(lbox >= h and pos + lbox <= len(data), f"{where}: JUMBF box {tbox!r} out of bounds")
        body = data[pos + h:pos + lbox]
        w = f"{where}/{tbox.decode('latin-1')}"
        if tbox == b"jumb":
            found += check_jumbf(body, rel, allow, lim, ctx, where, depth + 1)
        elif tbox == b"jumd":
            _need(len(body) >= 17, f"{w}: description too short")
            tog, p = body[16], 17
            if tog & 0x02:
                e = body.find(b"\x00", p)
                _need(e >= 0, f"{w}: label not terminated")
                try:
                    found += scan_lines([body[p:e].decode("utf-8")], rel, allow, where=f"{w} label")
                except UnicodeDecodeError:
                    raise Malformed(f"{w}: label not valid UTF-8")
                p = e + 1
            if tog & 0x04:
                p += 4
            if tog & 0x08:
                p += 32
            _need(p <= len(body), f"{w}: description fields out of bounds")
            if tog & 0x10:
                found += check_jumbf(body[p:], rel, allow, lim, ctx, w, depth + 1)
            else:
                _need(p == len(body), f"{w}: {len(body) - p} unexpected bytes")
        elif tbox in (b"json", b"xml "):
            ok, enc, f = scan_bytes_as_text(body, rel, allow, w)
            _need(ok, f"{w}: not decodable ({enc})")
            found += f
        elif tbox == b"cbor":
            found += check_cbor(body, rel, allow, w)
        elif tbox == b"bfdb":
            _need(len(body) >= 2, f"{w}: too short")
            found += scan_lines(printable_runs(body[1:], 1), rel, allow, where=w)
        elif tbox == b"bidb":
            if body.startswith(b"\x89PNG\r\n\x1a\n"):
                found += check_png(body, rel, allow, lim, ctx, depth + 1)
            elif body.startswith(b"\xff\xd8"):
                found += check_jpeg(body, rel, allow, lim, ctx, depth + 1)
            else:
                ctx.skip(f"{w} embedded file of unknown type")
        elif tbox == b"c2sh":
            pass  # salt: random bytes by definition
        elif tbox in (b"free", b"skip"):
            if body.strip(b"\x00"):
                ctx.skip(f"{w} non-zero padding")
        else:
            ctx.skip(f"{w} box not inspected")
        pos += lbox
    return found


# ---------------------------------------------------------------- EXIF (TIFF) parser
TYPE_SIZE = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8, 11: 4, 12: 8, 13: 4}
EXIF_UNDEF_NUMERIC = {0x9000, 0xA000, 0x9101, 0xA300, 0xA301, 0xA302, 0x8828, 0xA20C, 0xA40B, 0x0002, 0x9214}
XP_TAGS = {0x9C9B: "XPTitle", 0x9C9C: "XPComment", 0x9C9D: "XPAuthor", 0x9C9E: "XPKeywords", 0x9C9F: "XPSubject"}
IFD_POINTERS = {0x8769: "EXIF", 0x8825: "GPS", 0xA005: "INTEROP", 0x014A: "SUBIFD"}


def _charset_text(raw: bytes, e: str, what: str, ctx: Ctx, where: str):
    """UserComment / GPSProcessingMethod style value: 8-byte charset header + data."""
    head, val = raw[:8], raw[8:]
    if head.startswith(b"ASCII"):
        return val.rstrip(b"\x00 ").decode("latin-1")
    if head.startswith(b"UNICODE"):
        val = val.rstrip(b"\x00") if len(val.rstrip(b"\x00")) % 2 == 0 else val.rstrip(b"\x00") + b"\x00"
        if len(val) % 2:
            raise Malformed(f"{where} {what}: UTF-16 value has odd length")
        try:
            return val.decode("utf-16-le" if e == "<" else "utf-16-be")
        except UnicodeDecodeError:
            raise Malformed(f"{where} {what}: invalid UTF-16")
    if head == b"\x00" * 8 or not head:
        return val.rstrip(b"\x00 ").decode("latin-1")
    ctx.skip(f"{where} {what} charset {head[:5]!r}")
    return ""


def exif_findings(tiff: bytes, rel: str, allow: list, where: str, lim: dict, ctx: Ctx, depth: int = 0) -> list:
    """Bounds-checked TIFF/EXIF walk over IFD0/IFD1/EXIF/GPS/INTEROP/SubIFDs. Every ASCII value, XP* (UTF-16),
    UserComment, XMP, ICC and the IFD1 JPEG thumbnail are inspected; MakerNote and unknown UNDEFINED blobs
    are recorded as not inspected."""
    _need(len(tiff) >= 8, f"{where}: EXIF too short")
    e = {b"II": "<", b"MM": ">"}.get(tiff[:2])
    _need(e is not None, f"{where}: bad EXIF byte order")
    _need(struct.unpack(e + "H", tiff[2:4])[0] == 42, f"{where}: bad TIFF magic")
    texts, found, gps, seen = [], [], 0, set()
    todo = [(struct.unpack(e + "I", tiff[4:8])[0], "IFD0")]
    thumb = {}
    while todo:
        off, kind = todo.pop()
        if off in seen:
            continue
        _need(len(seen) < 64, f"{where}: too many IFDs")
        seen.add(off)
        _need(off + 2 <= len(tiff), f"{where}: {kind} offset out of bounds")
        n = struct.unpack(e + "H", tiff[off:off + 2])[0]
        _need(n <= 1000 and off + 2 + n * 12 + 4 <= len(tiff), f"{where}: {kind} entry table out of bounds")
        if kind == "GPS":
            gps += n
        for i in range(n):
            p = off + 2 + i * 12
            tag, typ, cnt = struct.unpack(e + "HHI", tiff[p:p + 8])
            _need(typ in TYPE_SIZE, f"{where}: {kind} tag {tag:#06x} has unknown type {typ}")
            size = TYPE_SIZE[typ] * cnt
            if size <= 4:
                raw = tiff[p + 8:p + 8 + size]
            else:
                voff = struct.unpack(e + "I", tiff[p + 8:p + 12])[0]
                _need(voff + size <= len(tiff), f"{where}: {kind} tag {tag:#06x} value out of bounds")
                raw = tiff[voff:voff + size]
            if tag in IFD_POINTERS and typ in (4, 13) and kind in ("IFD0", "EXIF", "IFD1"):
                for k in range(cnt):
                    todo.append((struct.unpack(e + "I", raw[4 * k:4 * k + 4])[0], IFD_POINTERS[tag]))
            elif typ == 2:
                texts.append((f"{kind} {tag:#06x}", raw.rstrip(b"\x00").decode("latin-1")))
            elif tag in XP_TAGS and kind == "IFD0":
                _need(len(raw) % 2 == 0, f"{where}: {XP_TAGS[tag]} UTF-16 value has odd length")
                try:
                    texts.append((XP_TAGS[tag], raw.decode("utf-16-le").rstrip("\x00")))
                except UnicodeDecodeError:
                    raise Malformed(f"{where}: {XP_TAGS[tag]} invalid UTF-16")
            elif (tag == 0x9286 and kind == "EXIF") or (tag in (0x001B, 0x001C) and kind == "GPS"):
                texts.append((f"{kind} {tag:#06x}", _charset_text(raw, e, f"tag {tag:#06x}", ctx, where)))
            elif tag == 0x927C:
                ctx.skip(f"{where} MakerNote (vendor binary)")
            elif tag == 0x02BC:  # XMP packet
                ok, enc, f = scan_bytes_as_text(raw, rel, allow, f"{where} XMP")
                _need(ok, f"{where}: XMP not decodable ({enc})")
                found += f
            elif tag == 0x8773:  # ICC profile
                found += check_icc(raw, rel, allow, lim, ctx, f"{where} ICC")
            elif tag == 0x83BB:
                ctx.skip(f"{where} IPTC block")
            elif tag in (0x0201, 0x0202) and kind == "IFD1" and typ in (3, 4):
                thumb[tag] = struct.unpack(e + ("I" if typ == 4 else "H"), raw[:TYPE_SIZE[typ]])[0]
            elif typ == 7 and size > 4 and tag not in EXIF_UNDEF_NUMERIC:
                ctx.skip(f"{where} {kind} UNDEFINED tag {tag:#06x}")
        nxt = struct.unpack(e + "I", tiff[off + 2 + n * 12:off + 6 + n * 12])[0]
        if nxt and kind == "IFD0":
            todo.append((nxt, "IFD1"))
    if 0x0201 in thumb:
        o, ln = thumb[0x0201], thumb.get(0x0202, 0)
        _need(ln and o + ln <= len(tiff), f"{where}: thumbnail out of bounds")
        found += check_jpeg(tiff[o:o + ln], rel, allow, lim, ctx, depth + 1)
    if gps:
        found.append({"path": rel, "line": 0, "rule": "exif_gps_location", "kind": "personal_data",
                      "sample": f"{gps} GPS tags", "location": where})
    for tag, txt in texts:
        found += scan_lines(txt.splitlines(), rel, allow, where=f"{where} {tag}")
    return found


# ---------------------------------------------------------------- PNG
PNG_NO_TEXT = {"IHDR", "PLTE", "IDAT", "IEND", "tRNS", "cHRM", "gAMA", "sBIT", "sRGB", "bKGD", "hIST", "pHYs",
               "tIME", "cICP", "mDCV", "mDCv", "cLLI", "cLLi", "acTL", "fcTL", "fdAT", "sCAL", "oFFs"}


def check_png(data: bytes, rel: str, allow: list, lim: dict, ctx: Ctx, depth: int = 0) -> list:
    _need(depth <= 4, "embedded images nested too deep")
    _need(data.startswith(b"\x89PNG\r\n\x1a\n"), "not a PNG signature")
    pos, first, total_meta, found, seen_idat = 8, True, 0, [], False
    while True:
        _need(pos + 8 <= len(data), "truncated PNG: chunk header missing (no IEND)")
        length, ctype = struct.unpack(">I4s", data[pos:pos + 8])
        _need(length <= lim["png_max_chunk_bytes"] and length <= 0x7FFFFFFF, f"chunk length {length} over limit")
        _need(re.fullmatch(rb"[A-Za-z]{4}", ctype) is not None, f"invalid chunk type {ctype!r}")
        end = pos + 12 + length
        _need(end <= len(data), f"chunk {ctype.decode()} runs past end of file")
        body = data[pos + 8:pos + 8 + length]
        crc = struct.unpack(">I", data[pos + 8 + length:end])[0]
        if zlib.crc32(ctype + body) & 0xFFFFFFFF != crc:
            raise Malformed(f"CRC mismatch in chunk {ctype.decode()}")
        t = ctype.decode()
        _need(not first or t == "IHDR", "first chunk is not IHDR")
        _need(t != "IHDR" or (first and length == 13), f"IHDR must be the first chunk and exactly 13 bytes (got {length})")
        _need(t != "IEND" or length == 0, f"IEND length must be 0 bytes, got {length}")
        seen_idat = seen_idat or (t == "IDAT" and length > 0)
        first = False
        text = None
        if t == "tEXt":
            k, _, v = body.partition(b"\x00")
            text = k.decode("latin-1") + ": " + v.decode("latin-1")
        elif t == "zTXt":
            k, _, rest = body.partition(b"\x00")
            _need(bool(rest) and rest[0] == 0, "zTXt: unknown compression method")
            text = k.decode("latin-1") + ": " + _bounded_inflate(rest[1:], lim["meta_max_decompressed_bytes"]).decode("latin-1")
        elif t == "iTXt":
            k, _, rest = body.partition(b"\x00")
            _need(len(rest) >= 2, "iTXt too short")
            flag, method, rest = rest[0], rest[1], rest[2:]
            lang, _, rest = rest.partition(b"\x00")
            tkey, _, txt = rest.partition(b"\x00")
            if flag:
                _need(method == 0, "iTXt: unknown compression method")
                txt = _bounded_inflate(txt, lim["meta_max_decompressed_bytes"])
            try:
                text = k.decode("latin-1") + ": " + lang.decode("ascii") + " " + tkey.decode("utf-8") + " " + txt.decode("utf-8")
            except UnicodeDecodeError:
                raise Malformed("iTXt text is not valid UTF-8")
        elif t == "eXIf":
            found += exif_findings(body, rel, allow, "PNG eXIf", lim, ctx, depth)
        elif t == "iCCP":
            name, _, rest = body.partition(b"\x00")
            _need(bool(rest) and rest[0] == 0, "iCCP: unknown compression method")
            found += scan_lines([name.decode("latin-1")], rel, allow, where="PNG iCCP name")
            found += check_icc(_bounded_inflate(rest[1:], lim["icc_max_bytes"]), rel, allow, lim, ctx, "PNG iCCP")
        elif t == "sPLT":
            found += scan_lines([body.partition(b"\x00")[0].decode("latin-1")], rel, allow, where="PNG sPLT name")
        elif t == "pCAL":
            text = " ".join(x.decode("latin-1") for x in body.split(b"\x00"))
        elif t == "caBX":
            found += check_jumbf(body, rel, allow, lim, ctx, "PNG caBX (C2PA)")
        elif t not in PNG_NO_TEXT:
            ctx.skip(f"PNG chunk {t}")
        if text is not None:
            total_meta += len(text)
            _need(total_meta <= lim["meta_max_total_bytes"], "total PNG text metadata over limit")
            found += scan_lines(text.splitlines(), rel, allow, where=f"PNG {t} chunk")
        pos = end
        if t == "IEND":
            _need(seen_idat, "PNG has no non-empty IDAT image data")
            _need(pos == len(data), f"{len(data) - pos} bytes of trailing data after IEND")
            return found


# ---------------------------------------------------------------- JPEG
def check_jpeg(data: bytes, rel: str, allow: list, lim: dict, ctx: Ctx, depth: int = 0) -> list:
    _need(depth <= 4, "embedded images nested too deep")
    _need(data.startswith(b"\xff\xd8"), "not a JPEG (no SOI)")
    pos, found, total = 2, [], 0
    icc, xmp_ext, jp = {}, {}, {}

    def finish():
        out = []
        if icc:
            cnt = {c for c, _ in icc.values()}
            _need(len(cnt) == 1 and sorted(icc) == list(range(1, cnt.pop() + 1)), "JPEG ICC profile chunks incomplete")
            out += check_icc(b"".join(icc[k][1] for k in sorted(icc)), rel, allow, lim, ctx, "JPEG APP2 ICC")
        for guid, (full, pieces) in xmp_ext.items():
            buf = bytearray(full); covered = 0
            for off, d in sorted(pieces):
                _need(off == covered and off + len(d) <= full, "JPEG extended XMP chunks overlap or leave gaps")
                buf[off:off + len(d)] = d; covered += len(d)
            _need(covered == full, "JPEG extended XMP incomplete")
            ok, enc, f = scan_bytes_as_text(bytes(buf), rel, allow, "JPEG extended XMP")
            _need(ok, f"extended XMP not decodable ({enc})")
            out += f
        for en, segs in jp.items():
            seqs = sorted(segs)
            _need(seqs == list(range(seqs[0], seqs[0] + len(seqs))), "JPEG APP11 JUMBF segments incomplete")
            payload = segs[seqs[0]] + b"".join(segs[z][8:] for z in seqs[1:])
            out += check_jumbf(payload, rel, allow, lim, ctx, "JPEG APP11 (C2PA)")
        return out

    while True:
        _need(pos + 4 <= len(data), "truncated JPEG before SOS/EOI")
        _need(data[pos] == 0xFF, f"expected marker at {pos}")
        marker = data[pos + 1]
        if marker == 0xFF:
            pos += 1; continue
        if marker == 0xD9:
            raise Malformed("JPEG EOI before SOS (no image data)")
        if 0xD0 <= marker <= 0xD7 or marker == 0x01:
            pos += 2; continue
        seglen = struct.unpack(">H", data[pos + 2:pos + 4])[0]
        _need(seglen >= 2 and pos + 2 + seglen <= len(data), f"segment {marker:#04x} length out of bounds")
        seg = data[pos + 4:pos + 2 + seglen]
        if marker == 0xE0:
            if seg.startswith(b"JFXX\x00") and len(seg) > 5 and seg[5] == 0x10:
                found += check_jpeg(seg[6:], rel, allow, lim, ctx, depth + 1)
            elif not (seg.startswith(b"JFIF\x00") or seg.startswith(b"JFXX\x00")):
                ctx.skip("JPEG APP0 (not JFIF)")
        elif marker == 0xE1 and seg.startswith(b"Exif\x00\x00"):
            found += exif_findings(seg[6:], rel, allow, "JPEG APP1 EXIF", lim, ctx, depth)
        elif marker == 0xE1 and seg.startswith(b"http://ns.adobe.com/xap/1.0/\x00"):
            total += len(seg)
            ok, enc, f = scan_bytes_as_text(seg[29:], rel, allow, "JPEG XMP")
            _need(ok, f"XMP not decodable ({enc})")
            found += f
        elif marker == 0xE1 and seg.startswith(b"http://ns.adobe.com/xmp/extension/\x00"):
            h = seg[35:]
            _need(len(h) >= 40, "extended XMP header too short")
            guid, full, off = h[:32], struct.unpack(">I", h[32:36])[0], struct.unpack(">I", h[36:40])[0]
            _need(full <= lim["meta_max_total_bytes"], "extended XMP over limit")
            xmp_ext.setdefault(guid, (full, []))[1].append((off, h[40:]))
            total += len(h)
        elif marker == 0xE2 and seg.startswith(b"ICC_PROFILE\x00"):
            _need(len(seg) >= 14, "ICC chunk too short")
            _need(seg[12] not in icc, "duplicate ICC chunk")
            icc[seg[12]] = (seg[13], seg[14:])
            total += len(seg)
        elif marker == 0xEB and seg.startswith(b"JP"):
            _need(len(seg) >= 8, "APP11 JUMBF segment too short")
            en, z = struct.unpack(">HI", seg[2:8])
            _need(z not in jp.get(en, {}), "duplicate APP11 segment")
            jp.setdefault(en, {})[z] = seg[8:]
            total += len(seg)
        elif marker == 0xEE and seg.startswith(b"Adobe"):
            pass  # fixed colour-transform flags
        elif marker == 0xFE:
            total += len(seg)
            found += scan_lines(seg.decode("latin-1").splitlines(), rel, allow, where="JPEG COM")
        elif 0xE0 <= marker <= 0xEF:
            ctx.skip(f"JPEG APP{marker - 0xE0} {printable_runs(seg[:20], 2)[:1]}")
        _need(total <= lim["meta_max_total_bytes"], "JPEG metadata over limit")
        if marker == 0xDA:
            _need(data[-2:] == b"\xff\xd9", "JPEG has no EOI at exact end of file (truncated or trailing data)")
            return found + finish()
        pos += 2 + seglen


# ---------------------------------------------------------------- WEBP (RIFF)
def check_webp(data: bytes, rel: str, allow: list, lim: dict, ctx: Ctx) -> list:
    _need(len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP", "not a RIFF/WEBP file")
    riff_size = struct.unpack("<I", data[4:8])[0]
    _need(riff_size + 8 == len(data), f"RIFF size {riff_size + 8} != file size {len(data)}")
    pos, found, seen_img = 12, [], False
    while pos < len(data):
        _need(pos + 8 <= len(data), "truncated WEBP chunk header")
        fourcc, size = data[pos:pos + 4], struct.unpack("<I", data[pos + 4:pos + 8])[0]
        end = pos + 8 + size + (size & 1)
        _need(end <= len(data), f"chunk {fourcc!r} including padding runs past end of file")
        _need(not (size & 1) or data[end - 1] == 0, f"chunk {fourcc!r} has a non-zero padding byte")
        body = data[pos + 8:pos + 8 + size]
        if fourcc == b"EXIF":
            found += exif_findings(body[6:] if body.startswith(b"Exif\x00\x00") else body, rel, allow, "WEBP EXIF", lim, ctx)
        elif fourcc == b"XMP ":
            ok, enc, f = scan_bytes_as_text(body, rel, allow, "WEBP XMP")
            _need(ok, f"XMP not decodable ({enc})")
            found += f
        elif fourcc == b"ICCP":
            found += check_icc(body, rel, allow, lim, ctx, "WEBP ICCP")
        elif fourcc == b"C2PA":
            found += check_jumbf(body, rel, allow, lim, ctx, "WEBP C2PA")
        elif fourcc in (b"VP8 ", b"VP8L", b"VP8X", b"ANIM", b"ANMF", b"ALPH"):
            seen_img = seen_img or fourcc in (b"VP8 ", b"VP8L", b"ANMF")
        else:
            raise Malformed(f"unknown WEBP chunk {fourcc!r}")
        pos = end
    _need(seen_img, "WEBP has no image chunk")
    return found


# ---------------------------------------------------------------- ISO-BMFF (MP4/MOV/M4A)
BMFF_CONTAINERS = {b"moov", b"trak", b"mdia", b"minf", b"stbl", b"edts", b"dinf", b"mvex", b"moof", b"traf",
                   b"mfra", b"tref", b"sinf", b"schi", b"rinf", b"gmhd"}
BMFF_STRUCT = {b"ftyp", b"mvhd", b"tkhd", b"mdhd", b"hdlr", b"vmhd", b"smhd", b"nmhd", b"sthd", b"hmhd", b"dref",
               b"stsd", b"stts", b"ctts", b"stss", b"stsc", b"stsz", b"stz2", b"stco", b"co64", b"sbgp", b"sgpd",
               b"sdtp", b"elst", b"mehd", b"trex", b"mfhd", b"tfhd", b"trun", b"tfdt", b"sidx", b"styp", b"pdin",
               b"mfro", b"tfra", b"saiz", b"saio", b"subs", b"cslg", b"stps", b"iods", b"tmcd", b"gmin", b"text",
               b"chap", b"frma", b"schm", b"tenc", b"pssh", b"load", b"clef", b"prof", b"enof", b"tapt", b"kind",
               b"elng", b"txtC", b"leva", b"ssix", b"prft", b"emsg", b"fiel", b"colr", b"pasp", b"btrt"}
UUID_C2PA = bytes.fromhex("d8fec3d61b0e483c92975828877ec481")
UUID_XMP = bytes.fromhex("be7acfcb97a942e89c71999491e3afac")


def _bmff_boxes(b: bytes, base_where: str):
    pos = 0
    while pos < len(b):
        _need(pos + 8 <= len(b), f"{base_where}: box header truncated")
        size, t = struct.unpack(">I4s", b[pos:pos + 8]); h = 8
        if size == 1:
            _need(pos + 16 <= len(b), f"{base_where}: largesize truncated")
            size = struct.unpack(">Q", b[pos + 8:pos + 16])[0]; h = 16
        elif size == 0:
            size = len(b) - pos
        _need(size >= h and pos + size <= len(b), f"{base_where}: box {t!r} out of bounds")
        if t == b"uuid":
            _need(size >= h + 16, f"{base_where}: uuid box too short")
        yield t, b[pos + h:pos + size]
        pos += size


def _bmff_ilst_value(t: bytes, body: bytes, rel, allow, lim, ctx, where) -> list:
    found = []
    for dt_, db in _bmff_boxes(body, where):
        if dt_ == b"data":
            _need(len(db) >= 8, f"{where}: data box too short")
            typ = struct.unpack(">I", db[:4])[0] & 0xFFFFFF
            val = db[8:]
            if typ == 1:
                try:
                    found += scan_lines(val.decode("utf-8").splitlines(), rel, allow, where=where)
                except UnicodeDecodeError:
                    raise Malformed(f"{where}: UTF-8 value invalid")
            elif typ == 2:
                try:
                    found += scan_lines(val.decode("utf-16-be").splitlines(), rel, allow, where=where)
                except UnicodeDecodeError:
                    raise Malformed(f"{where}: UTF-16 value invalid")
            elif typ == 13:
                found += check_jpeg(val, rel, allow, lim, ctx, 1)
            elif typ == 14:
                found += check_png(val, rel, allow, lim, ctx, 1)
            elif typ in (0, 21, 22, 23, 24, 65, 66, 67, 74, 75, 76, 77, 78):
                found += scan_lines(printable_runs(val), rel, allow, where=where) if typ == 0 else []
            else:
                ctx.skip(f"{where} data type {typ}")
        elif dt_ in (b"mean", b"name"):
            found += scan_lines(printable_runs(db, 1), rel, allow, where=where)
        else:
            ctx.skip(f"{where} item box {dt_!r}")
    return found


def _bmff_walk(b: bytes, rel, allow, lim, ctx, where, depth=0) -> list:
    _need(depth <= 16, f"{where}: boxes nested too deep")
    found = []
    for t, body in _bmff_boxes(b, where):
        w = f"{where}/{t.decode('latin-1')}"
        if t in BMFF_CONTAINERS:
            found += _bmff_walk(body, rel, allow, lim, ctx, w, depth + 1)
        elif t in BMFF_STRUCT:
            found += scan_lines(printable_runs(body), rel, allow, where=w)  # handler names, compressor names, URLs
        elif t in (b"mdat", b"idat"):
            pass  # media payload, not a metadata section (see README limitations)
        elif t in (b"free", b"skip", b"wide"):
            found += scan_lines(printable_runs(body), rel, allow, where=w)
        elif t == b"udta":
            found += _bmff_udta(body, rel, allow, lim, ctx, w, depth + 1)
        elif t == b"meta":
            _need(len(body) >= 4, f"{w}: too short")
            found += _bmff_meta(_meta_inner(body), rel, allow, lim, ctx, w, depth + 1)
        elif t == b"uuid":
            found += _bmff_uuid(body, rel, allow, lim, ctx, w)
        else:
            ctx.skip(f"MP4 box {w}")
    return found


def _meta_inner(body: bytes) -> bytes:
    """ISO 'meta' is a full box (4 bytes version/flags); QuickTime 'meta' starts directly with a child box."""
    return body if body[4:8] == b"hdlr" else body[4:]


def _bmff_meta(body, rel, allow, lim, ctx, where, depth) -> list:
    found = []
    for t, b in _bmff_boxes(body, where):
        w = f"{where}/{t.decode('latin-1')}"
        if t == b"hdlr":
            found += scan_lines(printable_runs(b), rel, allow, where=w)
        elif t == b"ilst":
            for it, ib in _bmff_boxes(b, w):
                found += _bmff_ilst_value(it, ib, rel, allow, lim, ctx, f"{w}/{it.decode('latin-1')}")
        elif t == b"keys":
            found += scan_lines(printable_runs(b, 1), rel, allow, where=w)
        elif t in (b"free", b"skip"):
            found += scan_lines(printable_runs(b), rel, allow, where=w)
        else:
            ctx.skip(f"MP4 box {w}")
    return found


def _bmff_udta(body, rel, allow, lim, ctx, where, depth) -> list:
    found = []
    for t, b in _bmff_boxes(body, where):
        w = f"{where}/{t.decode('latin-1')}"
        if t == b"meta":
            _need(len(b) >= 4, f"{w}: too short")
            found += _bmff_meta(_meta_inner(b), rel, allow, lim, ctx, w, depth + 1)
        elif t[:1] == b"\xa9":  # QuickTime text atom(s): [len16][lang16][text]
            p = 0
            while p + 4 <= len(b):
                ln = struct.unpack(">H", b[p:p + 2])[0]
                _need(p + 4 + ln <= len(b), f"{w}: text atom out of bounds")
                found += scan_lines(b[p + 4:p + 4 + ln].decode("latin-1").splitlines(), rel, allow, where=w)
                p += 4 + ln
            _need(p == len(b), f"{w}: trailing bytes in text atom")
        elif t == b"XMP_":
            ok, enc, f = scan_bytes_as_text(b, rel, allow, w)
            _need(ok, f"{w}: not decodable ({enc})")
            found += f
        elif t in (b"name", b"free", b"skip"):
            found += scan_lines(printable_runs(b), rel, allow, where=w)
        else:
            ctx.skip(f"MP4 box {w}")
    return found


def _bmff_uuid(body, rel, allow, lim, ctx, where) -> list:
    u, rest = body[:16], body[16:]
    if u == UUID_C2PA:
        _need(len(rest) >= 5, f"{where}: C2PA box too short")
        e = rest.find(b"\x00", 4)
        _need(e >= 0, f"{where}: C2PA purpose not terminated")
        purpose = rest[4:e]
        if purpose == b"manifest":
            _need(len(rest) >= e + 9, f"{where}: C2PA manifest box too short")
            return check_jumbf(rest[e + 9:], rel, allow, lim, ctx, f"{where} (C2PA)")
        ctx.skip(f"{where} C2PA purpose {purpose!r}")
        return []
    if u == UUID_XMP:
        ok, enc, f = scan_bytes_as_text(rest, rel, allow, f"{where} XMP")
        _need(ok, f"{where}: XMP not decodable ({enc})")
        return f
    ctx.skip(f"MP4 uuid box {u.hex()}")
    return []


def check_bmff(path: Path, rel: str, allow: list, lim: dict, ctx: Ctx) -> list:
    """Top level read with seeks (mdat is never loaded); every other top-level box is read and walked."""
    size = path.stat().st_size
    found, pos, seen_ftyp = [], 0, False
    with open(path, "rb") as f:
        while pos < size:
            f.seek(pos)
            hdr = f.read(16)
            _need(len(hdr) >= 8, "MP4 box header truncated")
            bsz, t = struct.unpack(">I4s", hdr[:8]); h = 8
            if bsz == 1:
                _need(len(hdr) == 16, "MP4 largesize truncated")
                bsz = struct.unpack(">Q", hdr[8:16])[0]; h = 16
            elif bsz == 0:
                bsz = size - pos
            _need(bsz >= h and pos + bsz <= size, f"MP4 top-level box {t!r} out of bounds")
            _need(re.fullmatch(rb"[\x20-\x7e\xa9]{4}", t) is not None, f"MP4 box type {t!r} invalid")
            if pos == 0:
                _need(t in (b"ftyp", b"styp", b"free", b"skip", b"wide", b"moov"), "MP4 does not start with ftyp")
            seen_ftyp = seen_ftyp or t == b"ftyp"
            if t not in (b"mdat",):
                _need(bsz - h <= lim["bmff_max_box_bytes"], f"MP4 box {t!r} larger than limit")
                f.seek(pos + h)
                body = f.read(bsz - h)
                _need(len(body) == bsz - h, "MP4 box truncated")
                one = struct.pack(">I4s", 8 + len(body), t) + body if h == 8 else struct.pack(">I4sQ", 1, t, 16 + len(body)) + body
                found += _bmff_walk(one, rel, allow, lim, ctx, "MP4")
            pos += bsz
    _need(seen_ftyp, "MP4 has no ftyp box")
    return found


# ---------------------------------------------------------------- WAV (RIFF WAVE)
def check_wav(path: Path, rel: str, allow: list, lim: dict, ctx: Ctx) -> list:
    size = path.stat().st_size
    found = []
    with open(path, "rb") as f:
        hdr = f.read(12)
        _need(len(hdr) == 12 and hdr[:4] == b"RIFF" and hdr[8:12] == b"WAVE", "not a RIFF/WAVE file")
        _need(struct.unpack("<I", hdr[4:8])[0] + 8 == size, "RIFF size != file size")
        pos, seen = 12, set()
        while pos < size:
            f.seek(pos)
            ch = f.read(8)
            _need(len(ch) == 8, "WAV chunk header truncated")
            cid, csz = ch[:4], struct.unpack("<I", ch[4:8])[0]
            _need(pos + 8 + csz <= size, f"WAV chunk {cid!r} runs past end")
            seen.add(cid)
            w = f"WAV {cid.decode('latin-1')}"
            if cid != b"data":
                _need(csz <= lim["bmff_max_box_bytes"], f"{w} larger than limit")
                body = f.read(csz)
                if cid in (b"fmt ", b"fact", b"cue ", b"smpl", b"PEAK", b"inst", b"plst"):
                    pass  # numeric structures
                elif cid == b"LIST":
                    _need(csz >= 4, f"{w} too short")
                    p = 4
                    while p + 8 <= csz:
                        sid, ssz = body[p:p + 4], struct.unpack("<I", body[p + 4:p + 8])[0]
                        _need(p + 8 + ssz <= csz, f"{w} sub-chunk out of bounds")
                        found += scan_lines(body[p + 8:p + 8 + ssz].rstrip(b"\x00").decode("latin-1").splitlines(),
                                            rel, allow, where=f"{w} {body[:4].decode('latin-1')}/{sid.decode('latin-1')}")
                        p += 8 + ssz + (ssz & 1)
                    _need(p >= csz - 1, f"{w} trailing bytes")
                elif cid in (b"bext", b"JUNK", b"junk", b"PAD ", b"FLLR"):
                    found += scan_lines(printable_runs(body), rel, allow, where=w)
                elif cid == b"iXML":
                    ok, enc, fx = scan_bytes_as_text(body.rstrip(b"\x00"), rel, allow, w)
                    _need(ok, f"{w}: not decodable ({enc})")
                    found += fx
                else:
                    ctx.skip(f"WAV chunk {cid!r}")
            pos += 8 + csz + (csz & 1)
        _need(b"fmt " in seen and b"data" in seen, "WAV without fmt/data chunk")
    return found


# ---------------------------------------------------------------- OOXML (xlsx/docx/pptx)
OOXML_TEXT = re.compile(r"\.(xml|rels|vml)$", re.I)


def check_ooxml(data: bytes, rel: str, allow: list, lim: dict, ctx: Ctx) -> list:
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
            found += checker(sub, rel, allow, lim, ctx)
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


BMFF_EXT = {".mp4", ".mov", ".m4a", ".m4v", ".3gp"}


def _media(cls_ok, found, ctx, note):
    if ctx.uninspected:
        shown = "; ".join(ctx.uninspected[:6]) + (f" (+{len(ctx.uninspected) - 6} more)" if len(ctx.uninspected) > 6 else "")
        return MEDIA_META_PARTIAL, found, f"{note}; NOT inspected: {shown}"
    return cls_ok, found, note


def classify_and_scan(p: Path, rel: str, cfg: dict, allow: list):
    """Classify and scan ONE file (normally the staged copy). Returns (scan_class, findings, note)."""
    sc = {**DEFAULT_SCAN, **cfg.get("scan", {})}   # v1.1 configs lack some keys -> built-in defaults
    lim = {**DEFAULT_LIMITS, **sc.get("limits", {})}
    ext = p.suffix.lower()
    ctx = Ctx()
    try:
        if ext in cfg["text_extensions"]:
            ok, enc, found = scan_bytes_as_text(p.read_bytes(), rel, allow)
            if not ok:
                return UNVERIFIED, found, f"text file not losslessly decodable ({enc}); raw bytes scanned"
            return TEXT_SCANNED, found, f"full content scanned ({enc})"
        if ext in sc["ooxml_extensions"]:
            return _media(MEDIA_META_CHECKED, check_ooxml(p.read_bytes(), rel, allow, lim, ctx), ctx, "OOXML parts parsed and scanned")
        if ext in sc["nested_archive_extensions"]:
            return UNVERIFIED, [], "nested archive: contents not inspected"
        if ext == ".png":
            return _media(MEDIA_META_CHECKED, check_png(p.read_bytes(), rel, allow, lim, ctx), ctx,
                          "PNG chunks CRC/bounds checked; text, EXIF, ICC, C2PA inspected")
        if ext in (".jpg", ".jpeg"):
            return _media(MEDIA_META_CHECKED, check_jpeg(p.read_bytes(), rel, allow, lim, ctx), ctx,
                          "JPEG segments bounds checked; EXIF, XMP, ICC, COM, C2PA inspected")
        if ext == ".webp":
            return _media(MEDIA_META_CHECKED, check_webp(p.read_bytes(), rel, allow, lim, ctx), ctx,
                          "WEBP chunks bounds checked; EXIF, XMP, ICC, C2PA inspected")
        if ext in BMFF_EXT:
            found = check_bmff(p, rel, allow, lim, ctx)
            tags = ffprobe_tags(p)
            if tags is not None:
                found += scan_lines(tags, rel, allow, where="ffprobe tags")
            return _media(MEDIA_META_CHECKED, found, ctx, "MP4 box tree walked (udta/meta/ilst/uuid/C2PA inspected)"
                          + ("; ffprobe tags also scanned" if tags is not None else "; ffprobe not available (not needed for metadata)"))
        if ext == ".wav":
            return _media(MEDIA_META_CHECKED, check_wav(p, rel, allow, lim, ctx), ctx, "WAV chunks walked (LIST/INFO, bext, iXML inspected)")
        if ext in sc["ffprobe_extensions"]:
            tags = ffprobe_tags(p)
            if tags is None:
                return MEDIA_META_UNCHECKED, [], "ffprobe unavailable or failed: metadata NOT verified"
            return (MEDIA_META_PARTIAL, scan_lines(tags, rel, allow, where="container/stream tags"),
                    f"only ffprobe tags scanned ({len(tags)}); container not walked by an own parser")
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
