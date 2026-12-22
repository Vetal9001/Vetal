#!/usr/bin/env python3
"""FM-AUDIT-EXPORT v1.2 / FM-DELTA-001-R1.1 — TEST LAB.

Every test records EXPECTED and ACTUAL behaviour; the runner prints a table and writes
TEST_LAB_RESULTS.md / .json (folder: $FMAE_LAB_OUT or the system temp dir).
Synthetic data only — real projects are never touched.

    python3 fox-media/tools/fm-audit-export/tests/test_lab.py
"""
import contextlib
import hashlib
import io
import json
import os
import platform
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOL_DIR))
import export as E  # noqa: E402
import fmae_integrity as I  # noqa: E402
import fmae_scan as S  # noqa: E402

HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
FAKE_TOKEN = "ghp_" + "b" * 36           # built at runtime, not a real token
FAKE_MAIL = "test.person" + "@" + "mail.invalid"
RESULTS = []


# ---------------------------------------------------------------- synthetic file builders
def chunk(t: bytes, d: bytes, crc=None) -> bytes:
    c = zlib.crc32(t + d) & 0xFFFFFFFF if crc is None else crc
    return struct.pack(">I", len(d)) + t + d + struct.pack(">I", c)


def png(extra=b"", *, tail=b"", ihdr_first=True):
    ihdr = chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0))
    idat = chunk(b"IDAT", zlib.compress(b"\x00\x00"))
    body = (ihdr + extra + idat) if ihdr_first else (idat + ihdr + extra)
    return b"\x89PNG\r\n\x1a\n" + body + chunk(b"IEND", b"") + tail


def tiff(artist=None, gps=False) -> bytes:
    """Little-endian TIFF/EXIF block: IFD0 with optional Artist and optional GPS IFD (1 entry)."""
    entries, data = [], b""
    n = (1 if artist else 0) + (1 if gps else 0)
    ifd0_size = 2 + n * 12 + 4
    data_off = 8 + ifd0_size
    if artist:
        a = artist.encode() + b"\x00"
        entries.append(struct.pack("<HHII", 0x013B, 2, len(a), data_off + len(data)))
        data += a
    gps_ifd = b""
    if gps:
        gps_off = data_off + len(data)
        entries.append(struct.pack("<HHII", 0x8825, 4, 1, gps_off))
        gps_ifd = struct.pack("<H", 1) + struct.pack("<HHI4s", 0x0001, 2, 2, b"N\x00\x00\x00") + struct.pack("<I", 0)
    ifd0 = struct.pack("<H", n) + b"".join(entries) + struct.pack("<I", 0)
    return b"II*\x00" + struct.pack("<I", 8) + ifd0 + data + gps_ifd


def jpeg(exif: bytes | None = None, *, seg_len_override=None, truncate=False, com=None):
    out = b"\xff\xd8"
    if exif is not None:
        seg = b"Exif\x00\x00" + exif
        ln = len(seg) + 2 if seg_len_override is None else seg_len_override
        out += b"\xff\xe1" + struct.pack(">H", ln) + seg
    if com:
        c = com.encode()
        out += b"\xff\xfe" + struct.pack(">H", len(c) + 2) + c
    out += b"\xff\xda" + struct.pack(">H", 8) + b"\x01\x01\x00\x00\x3f\x00" + b"\x12\x34\x56"
    return out if truncate else out + b"\xff\xd9"


def webp(exif: bytes | None = None, *, bad_size=False):
    def ch(f, d):
        return f + struct.pack("<I", len(d)) + d + (b"\x00" if len(d) & 1 else b"")
    body = b"WEBP" + ch(b"VP8L", b"\x2f\x00\x00\x00\x00") + (ch(b"EXIF", exif) if exif is not None else b"")
    size = len(body) + (10 if bad_size else 0)
    return b"RIFF" + struct.pack("<I", size) + body


def xlsx(shared="hello", *, creator=None, vba=False, bomb=False, dup=False):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        z.writestr("_rels/.rels", '<?xml version="1.0"?><Relationships/>')
        z.writestr("xl/workbook.xml", '<?xml version="1.0"?><workbook/>')
        z.writestr("xl/sharedStrings.xml", f'<?xml version="1.0"?><sst><si><t>{shared}</t></si></sst>')
        core = f"<dc:creator>{creator}</dc:creator>" if creator else "<dc:creator></dc:creator>"
        z.writestr("docProps/core.xml", f'<?xml version="1.0"?><cp:coreProperties>{core}</cp:coreProperties>')
        if vba:
            z.writestr("xl/vbaProject.bin", b"\xd0\xcf\x11\xe0macro")
        if bomb:
            z.writestr("xl/worksheets/sheet1.xml", b"<a>" + b" " * (30 * 1024 * 1024) + b"</a>")
        if dup:
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                z.writestr("xl/workbook.xml", "<workbook/>")
    return buf.getvalue()


def make_video(path: Path, seconds=2, comment=None, size="320x568", rate="4M"):
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=size={size}:rate=30:duration={seconds}",
           "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}", "-c:v", "libx264", "-b:v", rate,
           "-minrate", rate, "-maxrate", rate, "-bufsize", "1M", "-x264-params", "nal-hrd=cbr", "-c:a", "aac", "-shortest"]
    if comment:
        cmd += ["-metadata", f"comment={comment}"]
    subprocess.run(cmd + [str(path)], check=True)


def git(repo, *a):
    return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, check=True).stdout.strip()


# ---------------------------------------------------------------- base
class Lab(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="fmae_lab_"))
        self.src = self.tmp / "PKG"
        self.out = self.tmp / "out"
        for d in ("package", "docs", "tests"):
            (self.src / d).mkdir(parents=True)
        (self.src / "package" / "main.py").write_text("x = 1\n")
        (self.src / "docs" / "README.md").write_text("# Demo\n")
        (self.src / "tests" / "qc.json").write_text('{"ok": true}\n')
        cfg = json.loads((TOOL_DIR / "config.json").read_text())
        cfg["projects"] = {"lab": {"name": "LAB", "prefix": "LAB", "package_version": "0", "source": ".",
                                   "archives": [{"id": "01_CODE", "title": "code", "include": ["package/**/*"]},
                                                {"id": "02_DOCS", "title": "docs", "include": ["docs/**/*", "*.md"]},
                                                {"id": "03_TESTS", "title": "tests", "include": ["tests/**/*", "**/*"]}]}}
        self.cfg = cfg
        self.cfg_path = self.tmp / "config.json"
        self.cfg_path.write_text(json.dumps(cfg))
        E.HOOKS.clear()

    def tearDown(self):
        E.HOOKS.clear()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def export(self, *extra):
        with contextlib.redirect_stdout(io.StringIO()):
            code = E.main(["--project", "lab", "--config", str(self.cfg_path), "--source", str(self.src), "--out", str(self.out), *extra])
        d = sorted(self.out.iterdir())[-1]
        return code, d, json.loads((d / "AUDIT_MANIFEST.json").read_text())

    def classify(self, name, data):
        p = self.tmp / name
        p.write_bytes(data)
        return S.classify_and_scan(p, name, self.cfg, [])

    def check(self, lab_id, title, expected, actual):
        ok = expected == actual
        RESULTS.append({"id": lab_id, "title": title, "expected": expected, "actual": actual, "result": "PASS" if ok else "FAIL"})
        self.assertEqual(expected, actual, f"{lab_id} {title}")


def cls_rule(res):
    cls, found, note = res
    return cls, sorted({f["rule"] for f in found})


# ---------------------------------------------------------------- PHASE 2: parsers and encodings
class T1_Parsers(Lab):
    def test_png_ok(self):
        self.check("L01", "valid PNG with clean tEXt", ("MEDIA_META_CHECKED", []),
                   cls_rule(self.classify("a.png", png(chunk(b"tEXt", b"Software\x00demo")))))

    def test_png_bad_crc(self):
        bad = chunk(b"tEXt", b"Author\x00x", crc=0x12345678)
        r = self.classify("a.png", png(bad))
        self.check("L02", "corrupted PNG CRC", ("UNVERIFIED", True), (r[0], "CRC mismatch" in r[2]))

    def test_png_chunk_past_eof(self):
        data = png()
        broken = data[:8] + struct.pack(">I", 10_000) + data[12:]
        r = self.classify("a.png", broken)
        self.check("L03", "malformed PNG chunk length past EOF", ("UNVERIFIED", True), (r[0], "past end" in r[2]))

    def test_png_truncated(self):
        r = self.classify("a.png", png()[:-6])
        self.check("L04", "truncated PNG (no IEND)", "UNVERIFIED", r[0])

    def test_png_trailing_data(self):
        r = self.classify("a.png", png(tail=b"hidden " + FAKE_TOKEN.encode()))
        self.check("L05", "PNG with data after IEND", ("UNVERIFIED", True), (r[0], "trailing data" in r[2]))

    def test_png_ihdr_not_first(self):
        r = self.classify("a.png", png(ihdr_first=False))
        self.check("L06", "PNG whose first chunk is not IHDR", "UNVERIFIED", r[0])

    def test_png_bad_chunk_type(self):
        r = self.classify("a.png", png(chunk(b"t3Xt", b"x")))
        self.check("L07", "PNG with invalid chunk type bytes", "UNVERIFIED", r[0])

    def test_png_decompression_bomb(self):
        bomb = zlib.compress(b"\x00" * (40 * 1024 * 1024), 9)
        r = self.classify("a.png", png(chunk(b"zTXt", b"Comment\x00\x00" + bomb)))
        self.check("L08", "zTXt decompression bomb (40 MB -> limit 1 MB)", ("UNVERIFIED", True), (r[0], "decompression bomb" in r[2]))

    def test_png_ztxt_secret(self):
        r = self.classify("a.png", png(chunk(b"zTXt", b"Comment\x00\x00" + zlib.compress(FAKE_TOKEN.encode()))))
        self.check("L09", "secret inside compressed zTXt", ("MEDIA_META_CHECKED", ["github_token"]), cls_rule(r))

    def test_png_exif_gps(self):
        r = self.classify("a.png", png(chunk(b"eXIf", tiff(gps=True))))
        self.check("L10", "PNG eXIf with GPS", ("MEDIA_META_CHECKED", ["exif_gps_location"]), cls_rule(r))

    def test_utf8_malformed(self):
        p = self.tmp / "n.md"
        p.write_bytes(b"line ok\nbroken \xff\xfe\xfd here\n")
        r = S.classify_and_scan(p, "n.md", self.cfg, [])
        self.check("L11", "malformed UTF-8 in .md (no secret)", ("UNVERIFIED", [], True), (r[0], r[1], "invalid UTF-8" in r[2]))

    def test_utf8_malformed_with_secret(self):
        p = self.tmp / "n.md"
        p.write_bytes(b"\xff\xfe\xfd\n" + f"k {FAKE_TOKEN}\n".encode())
        r = S.classify_and_scan(p, "n.md", self.cfg, [])
        self.check("L12", "secret behind invalid UTF-8 bytes still found (raw scan)", ("UNVERIFIED", ["github_token"]), cls_rule(r))

    def test_utf16_bom(self):
        p = self.tmp / "u.txt"
        p.write_bytes(f"mail {FAKE_MAIL}\n".encode("utf-16"))
        self.check("L13", "UTF-16 with BOM decoded strictly and scanned", ("TEXT_SCANNED", ["email_address"]),
                   cls_rule(S.classify_and_scan(p, "u.txt", self.cfg, [])))

    def test_jpeg_clean_exif(self):
        self.check("L14", "JPEG with clean EXIF (Artist 'Studio')", ("MEDIA_META_CHECKED", []),
                   cls_rule(self.classify("a.jpg", jpeg(tiff(artist="Studio")))))

    def test_jpeg_gps(self):
        self.check("L15", "JPEG EXIF with GPS IFD", ("MEDIA_META_CHECKED", ["exif_gps_location"]),
                   cls_rule(self.classify("a.jpg", jpeg(tiff(gps=True)))))

    def test_jpeg_artist_email(self):
        self.check("L16", "JPEG EXIF Artist = e-mail", ("MEDIA_META_CHECKED", ["email_address"]),
                   cls_rule(self.classify("a.jpg", jpeg(tiff(artist=FAKE_MAIL)))))

    def test_jpeg_comment_token(self):
        self.check("L17", "JPEG COM segment with token", ("MEDIA_META_CHECKED", ["github_token"]),
                   cls_rule(self.classify("a.jpg", jpeg(com=f"t {FAKE_TOKEN}"))))

    def test_jpeg_bad_segment(self):
        self.check("L18", "JPEG segment length past EOF", "UNVERIFIED",
                   self.classify("a.jpg", jpeg(tiff(), seg_len_override=60000))[0])

    def test_jpeg_truncated(self):
        self.check("L19", "JPEG without EOI (truncated)", "UNVERIFIED", self.classify("a.jpg", jpeg(tiff(), truncate=True))[0])

    def test_jpeg_bad_exif_offset(self):
        t = bytearray(tiff(artist="Studio"))
        struct.pack_into("<I", t, 4, 5000)  # IFD0 offset out of bounds
        self.check("L20", "JPEG EXIF with IFD offset out of bounds", "UNVERIFIED", self.classify("a.jpg", jpeg(bytes(t)))[0])

    def test_webp_clean(self):
        self.check("L21", "WEBP with clean EXIF", ("MEDIA_META_CHECKED", []), cls_rule(self.classify("a.webp", webp(tiff(artist="Studio")))))

    def test_webp_gps(self):
        self.check("L22", "WEBP EXIF with GPS", ("MEDIA_META_CHECKED", ["exif_gps_location"]),
                   cls_rule(self.classify("a.webp", webp(tiff(gps=True)))))

    def test_webp_bad_size(self):
        self.check("L23", "WEBP with wrong RIFF size", "UNVERIFIED", self.classify("a.webp", webp(bad_size=True))[0])

    def test_xlsx_clean(self):
        self.check("L24", "clean XLSX (no author)", ("MEDIA_META_CHECKED", []), cls_rule(self.classify("a.xlsx", xlsx())))

    def test_xlsx_token(self):
        self.check("L25", "XLSX sharedStrings with token", ("MEDIA_META_CHECKED", ["github_token"]),
                   cls_rule(self.classify("a.xlsx", xlsx(shared=FAKE_TOKEN))))

    def test_xlsx_author(self):
        self.check("L26", "XLSX docProps creator = person name", ("MEDIA_META_CHECKED", ["office_author_metadata"]),
                   cls_rule(self.classify("a.xlsx", xlsx(creator="Jan Novak"))))

    def test_xlsx_macro(self):
        r = self.classify("a.xlsx", xlsx(vba=True))
        self.check("L27", "XLSX with vbaProject.bin (macro)", ("UNVERIFIED", True), (r[0], "macro" in r[2]))

    def test_xlsx_bomb(self):
        r = self.classify("a.xlsx", xlsx(bomb=True))
        self.check("L28", "XLSX member with extreme compression ratio", ("UNVERIFIED", True), (r[0], "bomb" in r[2] or "too large" in r[2]))

    def test_xlsx_duplicate_member(self):
        r = self.classify("a.xlsx", xlsx(dup=True))
        self.check("L29", "XLSX with duplicate member names", ("UNVERIFIED", True), (r[0], "duplicate" in r[2]))


# ---------------------------------------------------------------- PHASE 2: export-level verification levels
class T2_Levels(Lab):
    def test_clean_pass(self):
        (self.src / "docs" / "sheet.png").write_bytes(png(chunk(b"tEXt", b"Software\x00demo")))
        code, d, m = self.export()
        self.check("L30", "fully verified package -> PASS, exit 0", ("PASS", 0, True), (m["status"], code, m["complete_verification"]))

    def test_clean_strict_pass(self):
        code, d, m = self.export("--strict")
        self.check("L31", "fully verified package in --strict -> PASS", ("PASS", 0), (m["status"], code))

    def test_unchecked_never_pass(self):
        (self.src / "docs" / "img.heic").write_bytes(b"\x00\x00\x00\x18ftypheic")
        code, d, m = self.export()
        f = [x for x in m["files"] if x["path"] == "docs/img.heic"][0]
        self.check("L32", "unchecked metadata -> verification NONE, never PASS",
                   ("NONE", "PASS_WITH_WARNINGS", False), (f["verification"], m["status"], m["complete_verification"]))

    def test_unchecked_strict(self):
        (self.src / "docs" / "img.heic").write_bytes(b"\x00\x00\x00\x18ftypheic")
        code, d, m = self.export("--strict")
        self.check("L33", "unchecked metadata in --strict -> INCOMPLETE, exit 4", ("INCOMPLETE", 4), (m["status"], code))

    @unittest.skipUnless(HAS_FFMPEG, "ffmpeg needed")
    def test_no_ffprobe(self):
        make_video(self.src / "tests" / "clip.mp4", seconds=1, rate="300k")
        real = shutil.which
        S.shutil.which = lambda n: None if n == "ffprobe" else real(n)
        E.shutil.which = S.shutil.which
        try:
            code, d, m = self.export()
        finally:
            S.shutil.which = real
            E.shutil.which = real
        f = [x for x in m["files"] if x["path"] == "tests/clip.mp4"][0]
        self.check("L34", "ffprobe missing -> MP4 MEDIA_META_UNCHECKED/NONE, no PASS",
                   ("MEDIA_META_UNCHECKED", "NONE", "PASS_WITH_WARNINGS"), (f["scan_class"], f["verification"], m["status"]))

    @unittest.skipUnless(HAS_FFMPEG, "ffmpeg needed")
    def test_no_ffprobe_oversize(self):
        make_video(self.src / "tests" / "big.mp4", seconds=2, rate="4M")
        size = (self.src / "tests" / "big.mp4").stat().st_size
        real = shutil.which
        S.shutil.which = lambda n: None if n in ("ffprobe", "ffmpeg") else real(n)
        E.shutil.which = S.shutil.which
        try:
            code, d, m = self.export("--max-mb", str(round(size / 1048576 * 0.5, 3)))
        finally:
            S.shutil.which = real
            E.shutil.which = real
        self.check("L35", "ffmpeg/ffprobe missing + oversize video -> withheld, no review copy, no PASS",
                   (1, 0, "PASS_WITH_WARNINGS"), (len(m["withheld"]), len(m["derived_files"]), m["status"]))

    def test_v11_config_compat(self):
        old = {"scan": {"unknown_policy": "exclude", "ffprobe_extensions": [".mp4"],
                        "meta_unchecked_extensions": [".jpg", ".gif"], "nested_archive_extensions": [".zip"]},
               "text_extensions": self.cfg["text_extensions"]}
        p = self.tmp / "a.xlsx"; p.write_bytes(xlsx(shared=FAKE_TOKEN))
        r = S.classify_and_scan(p, "a.xlsx", old, [])
        self.check("L68", "v1.1 config without new keys: XLSX still parsed, token still found",
                   ("MEDIA_META_CHECKED", ["github_token"]), cls_rule(r))

    def test_unverified_excluded(self):
        (self.src / "tests" / "blob.bin").write_bytes(b"\x00\x01binary")
        code, d, m = self.export()
        self.check("L36", "unknown binary excluded, listed, status not PASS",
                   (True, False, "PASS_WITH_WARNINGS"),
                   (any(e["path"] == "tests/blob.bin" for e in m["excluded"]), any(f["path"] == "tests/blob.bin" for f in m["files"]), m["status"]))


# ---------------------------------------------------------------- PHASE 1: integrity (TOCTOU, ZIP, manifest, parts)
class T3_Integrity(Lab):
    def test_toctou_after_stage(self):
        target = self.src / "docs" / "README.md"
        E.HOOKS["after_stage"] = lambda src: target.write_text(f"# Demo\nleak {FAKE_TOKEN}\n")
        code, d, m = self.export()
        with zipfile.ZipFile(d / "LAB_02_DOCS.zip") as z:
            packed = z.read("docs/README.md").decode()
        self.check("L37", "file changed after staging -> FAIL; ZIP holds the scanned (clean) version",
                   ("FAIL", False, False), (m["status"], FAKE_TOKEN in packed, m["originals_unchanged"]))

    def test_toctou_before_stage(self):
        target = self.src / "docs" / "README.md"

        def change(src):
            target.write_text("# Demo changed and longer\n")
        E.HOOKS["after_inventory"] = change
        code, d, m = self.export()
        self.check("L38", "file changed between inventory and staging -> FAIL with error",
                   ("FAIL", True), (m["status"], any("changed while being staged" in e for e in m["errors"])))

    def test_file_disappears(self):
        E.HOOKS["after_inventory"] = lambda src: (self.src / "tests" / "qc.json").unlink()
        code, d, m = self.export()
        self.check("L39", "file deleted between inventory and staging -> FAIL (missing file)",
                   ("FAIL", True), (m["status"], any("disappeared" in e for e in m["errors"])))

    def test_zip_corruption_detected(self):
        (self.src / "docs" / "notes.md").write_text("x" * 5000)
        code, d, m = self.export()
        zp = d / "LAB_02_DOCS.zip"
        b = bytearray(zp.read_bytes())
        b[60] ^= 0xFF
        zp.write_bytes(bytes(b))
        with contextlib.redirect_stdout(io.StringIO()):
            rc = E.verify_package(d)
        self.check("L40", "one flipped byte in a delivered ZIP -> --verify FAIL", 3, rc)

    def test_zip_truncated(self):
        code, d, m = self.export()
        zp = d / "LAB_02_DOCS.zip"
        zp.write_bytes(zp.read_bytes()[:-30])
        v = E.verify_zip(zp, [a for a in m["archives"] if a["archive"] == "LAB_02_DOCS.zip"][0]["members"])
        self.check("L41", "truncated ZIP -> verify FAIL", "FAIL", v["status"])

    def test_zip_duplicate_members(self):
        zp = self.tmp / "dup.zip"
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with zipfile.ZipFile(zp, "w") as z:
                z.writestr("a.txt", "one"); z.writestr("a.txt", "two")
        v = E.verify_zip(zp, [{"path": "a.txt", "sha256": hashlib.sha256(b"two").hexdigest()}])
        self.check("L42", "ZIP with duplicate member names -> FAIL", ("FAIL", True), (v["status"], any("duplicate" in e for e in v["errors"])))

    def test_zip_missing_member(self):
        zp = self.tmp / "m.zip"
        with zipfile.ZipFile(zp, "w") as z:
            z.writestr("a.txt", "one")
        v = E.verify_zip(zp, [{"path": "a.txt", "sha256": hashlib.sha256(b"one").hexdigest()},
                              {"path": "b.txt", "sha256": "0" * 64}])
        self.check("L43", "ZIP missing an expected member -> FAIL", ("FAIL", True), (v["status"], any("missing member" in e for e in v["errors"])))

    def test_zip_unsafe_name(self):
        zp = self.tmp / "u.zip"
        with zipfile.ZipFile(zp, "w") as z:
            z.writestr("../evil.txt", "x")
        v = E.verify_zip(zp, [{"path": "../evil.txt", "sha256": hashlib.sha256(b"x").hexdigest()}])
        self.check("L44", "ZIP member with path traversal -> FAIL", "FAIL", v["status"])

    def test_manifest_seal(self):
        code, d, m = self.export()
        with contextlib.redirect_stdout(io.StringIO()):
            ok = E.verify_package(d)
        mj = d / "AUDIT_MANIFEST.json"
        mm = json.loads(mj.read_text())
        mm["status"] = "PASS" if mm["status"] != "PASS" else "FAIL"
        mj.write_text(json.dumps(mm))
        with contextlib.redirect_stdout(io.StringIO()):
            bad = E.verify_package(d)
        self.check("L45", "sealed manifest verifies; edited manifest -> FAIL", (0, 3), (ok, bad))

    def test_canonical_json_stable(self):
        a = {"b": 1, "a": [1, {"y": "ž", "x": None}]}
        b = {"a": [1, {"x": None, "y": "ž"}], "b": 1}
        self.check("L46", "canonical JSON independent of key order", True, I.canonical_json(a) == I.canonical_json(b))

    def _parts(self):
        text = "# Title\nintro\n" + "".join(f"## Section {i}\n" + ("line of text\n" * 300) for i in range(6))
        return text, I.split_parts("PKG-1", text, cap=12000)

    def test_parts_ok(self):
        text, parts = self._parts()
        r = I.verify_parts(parts, "PKG-1")
        self.check("L47", "parts within 12,000 chars, reassemble to the exact full hash",
                   (True, "PASS", True), (all(len(p) <= 12000 for p in parts) and len(parts) > 1, r["status"],
                                          r.get("reassembled_sha256") == hashlib.sha256(text.encode()).hexdigest()))

    def test_parts_modified(self):
        _, parts = self._parts()
        parts[1] = parts[1].replace("line of text", "line of TEXT", 1)
        r = I.verify_parts(parts)
        self.check("L48", "one modified part -> FAIL", ("FAIL", True), (r["status"], any("modified" in e for e in r["errors"])))

    def test_parts_missing(self):
        _, parts = self._parts()
        r = I.verify_parts(parts[:1] + parts[2:])
        self.check("L49", "missing part -> FAIL", ("FAIL", True), (r["status"], any("missing parts" in e for e in r["errors"])))

    def test_parts_duplicate(self):
        _, parts = self._parts()
        r = I.verify_parts(parts + [parts[0]])
        self.check("L50", "duplicate part -> FAIL", ("FAIL", True), (r["status"], any("duplicate" in e for e in r["errors"])))

    def test_parts_order(self):
        _, parts = self._parts()
        r = I.verify_parts([parts[1], parts[0]] + parts[2:])
        self.check("L51", "parts out of order -> FAIL (order_ok false)", ("FAIL", False), (r["status"], r["order_ok"]))

    def test_parts_other_package(self):
        _, parts = self._parts()
        r = I.verify_parts([parts[0], I.split_parts("PKG-2", "# x\ny\n")[0]] + parts[1:])
        self.check("L52", "part from another package mixed in -> FAIL", "FAIL", r["status"])

    def test_parts_truncated(self):
        _, parts = self._parts()
        parts[-1] = parts[-1][:len(parts[-1]) // 2]
        r = I.verify_parts(parts)
        self.check("L53", "truncated part (end marker lost) -> FAIL", "FAIL", r["status"])

    def test_parts_crlf(self):
        _, parts = self._parts()
        r = I.verify_parts([p.replace("\n", "\r\n") for p in parts])
        self.check("L54", "CRLF line endings from phone copy -> still PASS", "PASS", r["status"])


# ---------------------------------------------------------------- PHASE 1: Git snapshot + STALE
class T4_GitStale(Lab):
    def setUp(self):
        super().setUp()
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "config", "user.email", "lab@example.com"); git(self.repo, "config", "user.name", "lab")
        (self.repo / "scope").mkdir()
        (self.repo / "scope" / "a.py").write_text("a = 1\n")
        (self.repo / ".gitignore").write_text("*.log\n")
        git(self.repo, "add", "-A"); git(self.repo, "commit", "-q", "-m", "c1")
        self.c1 = git(self.repo, "rev-parse", "HEAD")

    def test_snapshot_states(self):
        (self.repo / "scope" / "a.py").write_text("a = 2\n")
        (self.repo / "scope" / "new.py").write_text("n = 1\n")
        (self.repo / "scope" / "x.log").write_text("log\n")
        s = I.git_snapshot(self.repo, ["scope"])
        self.check("L55", "Git snapshot lists modified, untracked, ignored in scope",
                   (["scope/a.py"], ["scope/new.py"], ["scope/x.log"], False, self.c1),
                   (s["modified"], s["untracked"], s["ignored"], s["clean"], s["commit"]))

    def test_stale_commit(self):
        pkg = {"new_commit": self.c1, "branch": "main"}
        before = I.check_stale(self.repo, pkg)["status"]
        (self.repo / "scope" / "a.py").write_text("a = 3\n")
        git(self.repo, "commit", "-qam", "c2")
        after = I.check_stale(self.repo, pkg)["status"]
        self.check("L56", "package CURRENT at its commit, STALE after a new commit", ("CURRENT", "STALE"), (before, after))

    def test_stale_evidence(self):
        pkg = {"new_commit": self.c1, "inputs": {"scope/a.py": "a" * 64}, "snapshot_taken_utc": "2026-12-21T10:00:00+00:00"}
        ev = [{"id": "E1", "commit": self.c1, "inputs": {"scope/a.py": "a" * 64}, "produced_utc": "2026-12-21T10:05:00+00:00"},
              {"id": "E2", "commit": "0" * 40, "produced_utc": "2026-12-21T10:05:00+00:00"},
              {"id": "E3", "commit": self.c1, "inputs": {"scope/a.py": "b" * 64}, "produced_utc": "2026-12-21T10:05:00+00:00"},
              {"id": "E4", "commit": self.c1, "produced_utc": "2026-12-20T09:00:00+00:00"}]
        r = [x["status"] for x in I.check_evidence_fresh(pkg, ev)]
        self.check("L57", "old commit / old input hash / produced before snapshot -> STALE_EVIDENCE",
                   ["FRESH", "STALE_EVIDENCE", "STALE_EVIDENCE", "STALE_EVIDENCE"], r)

    def test_export_inside_git_detects_change(self):
        src = self.repo / "scope"
        cfg = dict(self.cfg)
        self.cfg_path.write_text(json.dumps(cfg))
        E.HOOKS["after_stage"] = lambda s: ((self.repo / "scope" / "b.py").write_text("b = 1\n"))
        with contextlib.redirect_stdout(io.StringIO()):
            code = E.main(["--project", "lab", "--config", str(self.cfg_path), "--source", str(src), "--out", str(self.out)])
        m = json.loads((sorted(self.out.iterdir())[-1] / "AUDIT_MANIFEST.json").read_text())
        self.check("L58", "export in Git scope: new file appears during export -> FAIL, snapshot not current",
                   ("FAIL", self.c1, False), (m["status"], m["git"]["commit"], m["git"]["still_current_at_end"]))


# ---------------------------------------------------------------- PHASE 3: hash-chained history
class T5_History(Lab):
    def _h(self):
        h = I.History(self.tmp / "history.jsonl", actor_verifier=lambda actor, action, proof, confirmation: proof == f"trusted:{actor}")
        h.append("CLAUDE", "package_built", audit_id="A1", commit="c" * 40, package_sha256="p" * 64, actor_proof="trusted:CLAUDE")
        h.append("AUDITOR", "verdict", audit_id="A1", verdict="CONDITIONAL", open_findings=["F-1"], owner_confirmation="cmsg_x", actor_proof="trusted:AUDITOR")
        h.append("OWNER", "decision", audit_id="A1", owner_confirmation="cmsg_y", data={"text": "fix F-1"}, actor_proof="trusted:OWNER")
        return h

    def test_chain_ok(self):
        h = self._h()
        v = h.verify()
        recs = h.records()
        self.check("L59", "3 records chained: each prev_hash = previous record_hash",
                   ("PASS", True), (v["status"], all(recs[i]["prev_hash"] == recs[i - 1]["record_hash"] for i in (1, 2))))

    def test_chain_tamper(self):
        h = self._h()
        lines = h.path.read_text().splitlines()
        r = json.loads(lines[1]); r["verdict"] = "PASS"; lines[1] = json.dumps(r, sort_keys=True)
        h.path.write_text("\n".join(lines) + "\n")
        self.check("L60", "edited verdict in record 2 -> chain BROKEN", "BROKEN", h.verify()["status"])

    def test_chain_delete(self):
        h = self._h()
        lines = h.path.read_text().splitlines()
        h.path.write_text("\n".join([lines[0], lines[2]]) + "\n")
        self.check("L61", "deleted record -> chain BROKEN", "BROKEN", h.verify()["status"])

    def test_chain_append_refused_when_broken(self):
        h = self._h()
        h.path.write_text(h.path.read_text().replace('"A1"', '"A2"', 1))
        try:
            h.append("CLAUDE", "fix_claimed", audit_id="A1", actor_proof="trusted:CLAUDE"); res = "appended"
        except ValueError:
            res = "refused"
        self.check("L62", "append on a broken chain is refused", "refused", res)

    def test_chain_garbage_line(self):
        h = self._h()
        with open(h.path, "a", encoding="utf-8") as f:
            f.write("{not json\n")
        self.check("L69", "garbage line appended to history -> BROKEN (no crash)", "BROKEN", h.verify()["status"])

    def test_history_refuses_unverified_actor(self):
        h = I.History(self.tmp / "untrusted.jsonl")
        try:
            h.append("OWNER", "baseline_promoted", audit_id="A1", owner_confirmation="looks-valid")
            result = "allowed"
        except PermissionError:
            result = "refused"
        self.check("L70", "caller-supplied OWNER label and confirmation are not authentication", "refused", result)

    def test_evidence_requires_all_package_inputs(self):
        pkg = {"new_commit": "c" * 40, "inputs": {"a.py": "a" * 64, "b.py": "b" * 64},
               "snapshot_taken_utc": "2026-12-21T10:00:00+00:00"}
        ev = [{"id": "E1", "commit": "c" * 40, "inputs": {"a.py": "a" * 64},
               "produced_utc": "2026-12-21T10:05:00+00:00"}]
        result = I.check_evidence_fresh(pkg, ev)[0]
        self.check("L71", "evidence missing one required package input -> STALE_EVIDENCE",
                   ("STALE_EVIDENCE", True), (result["status"], any("b.py" in x for x in result["why"])))

    def test_jpeg_eoi_before_scan_is_unverified(self):
        result = self.classify("early.jpg", b"\xff\xd8\xff\xd9" + FAKE_TOKEN.encode())
        self.check("L72", "JPEG EOI before SOS with appended bytes is unverified", "UNVERIFIED", result[0])

    def test_zlib_metadata_rejects_trailing_stream_bytes(self):
        try:
            S._bounded_inflate(zlib.compress(b"safe metadata") + b"TRAILING", 1024)
            result = "accepted"
        except S.Malformed:
            result = "rejected"
        self.check("L73", "compressed metadata with trailing stream bytes is rejected", "rejected", result)

    def test_png_rejects_invalid_ihdr_length(self):
        bad = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", b"bad") + chunk(b"IDAT", zlib.compress(b"\x00\x00")) + chunk(b"IEND", b"")
        result = self.classify("bad-ihdr.png", bad)
        self.check("L74", "PNG with non-13-byte IHDR is unverified", "UNVERIFIED", result[0])

    def test_evidence_rejects_invalid_hash_format(self):
        pkg = {"new_commit": "c" * 40, "inputs": {"a.py": "not-a-sha256"},
               "snapshot_taken_utc": "2026-12-21T10:00:00+00:00"}
        ev = [{"id": "E1", "commit": "c" * 40, "inputs": {"a.py": "not-a-sha256"},
               "produced_utc": "2026-12-21T10:05:00+00:00"}]
        result = I.check_evidence_fresh(pkg, ev)[0]
        self.check("L75", "matching placeholder input hashes are still stale", "STALE_EVIDENCE", result["status"])

    def test_history_noncanonical_json_is_broken_not_crash(self):
        h = self._h()
        lines = h.path.read_text().splitlines()
        rec = json.loads(lines[0])
        rec["data"] = {"not_json_number": float("nan")}
        lines[0] = json.dumps(rec, sort_keys=True)
        h.path.write_text("\n".join(lines) + "\n")
        self.check("L76", "non-finite JSON value in history -> BROKEN without exception", "BROKEN", h.verify()["status"])

    def test_roles(self):
        h = I.History(self.tmp / "h2.jsonl", actor_verifier=lambda actor, action, proof, confirmation: proof == f"trusted:{actor}")
        out = []
        for actor, action, kw in [("CLAUDE", "verdict", {}), ("CLAUDE", "baseline_promoted", {}),
                                  ("AUDITOR", "verdict", {}), ("OWNER", "baseline_promoted", {})]:
            try:
                h.append(actor, action, audit_id="A", actor_proof=f"trusted:{actor}", **kw); out.append("allowed")
            except PermissionError:
                out.append("refused")
        self.check("L63", "Claude cannot record verdicts/promote; verdict & promotion need owner confirmation",
                   ["refused", "refused", "refused", "refused"], out)


# ---------------------------------------------------------------- gates: incomplete DEEP, open P0/P1 baseline
class T6_Gates(Lab):
    def test_incomplete_deep(self):
        src = "src"
        pkg = {"changes": [{"path": "export.py", "critical": True, "status": "M"}], "diff": "x", "test_output": "y",
               "checksums": {"export.py": I.sha256_bytes(src.encode())}, "full_sources": {}}
        a = I.check_deep_complete(pkg)["status"]
        pkg["full_sources"]["export.py"] = src
        b = I.check_deep_complete(pkg)["status"]
        pkg["checksums"]["export.py"] = "not-a-real-checksum"
        c = I.check_deep_complete(pkg)["status"]
        self.check("L64", "DEEP requires full source plus a valid matching SHA-256", ("INCOMPLETE", "COMPLETE", "INCOMPLETE"), (a, b, c))

    def test_open_p1_baseline_escalates(self):
        base = {"verdict": "PASS", "findings": [{"id": "F-1", "severity": "P1", "state": "OPEN"}]}
        r = I.required_mode("DELTA", baseline=base, changes=[{"path": "README.md", "lines": 3}])
        self.check("L65", "baseline with open P1 -> DELTA escalated to DEEP", ("DEEP", True),
                   (r["mode"], "open P0/P1 finding in baseline" in r["reasons"]))

    def test_open_p0_blocks_promotion(self):
        f = [{"id": "F-0", "severity": "P0", "state": "FIX_CLAIMED"}]
        owner_check = lambda ref, proof: ref == "cmsg_owner" and proof == "signed-owner-proof"
        a = I.can_promote_baseline("PASS", f, "cmsg_owner", owner_verifier=owner_check, owner_proof="signed-owner-proof")["allowed"]
        f[0]["state"] = "VERIFIED_CLOSED"
        b = I.can_promote_baseline("PASS", f, "cmsg_owner", owner_verifier=owner_check, owner_proof="signed-owner-proof")["allowed"]
        c = I.can_promote_baseline("PASS", f, "cmsg_owner")["allowed"]
        self.check("L66", "open P0 blocks promotion; closed P0 + owner OK allows; no owner OK blocks", (False, True, False), (a, b, c))

    def test_release_event(self):
        r = I.required_mode("DELTA", baseline={"verdict": "PASS"}, changes=[], release_event=True)
        self.check("L67", "merge/deploy/publish -> RELEASE", "RELEASE", r["mode"])


# ---------------------------------------------------------------- runner
def main():
    out_dir = Path(os.environ.get("FMAE_LAB_OUT") or tempfile.gettempdir())
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    runner = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0)
    res = runner.run(suite)
    errors = [(str(t), tb.splitlines()[-1]) for t, tb in res.errors]
    env = f"Python {platform.python_version()}, {platform.system()} {platform.release()}, ffmpeg {'yes' if HAS_FFMPEG else 'no'}"
    lines = ["| ID | Test | Expected | Actual | Result |", "|---|---|---|---|---|"]
    for r in sorted(RESULTS, key=lambda x: x["id"]):
        lines.append(f"| {r['id']} | {r['title']} | `{r['expected']}` | `{r['actual']}` | {r['result']} |")
    n_pass = sum(r["result"] == "PASS" for r in RESULTS)
    summary = (f"TEST LAB: {len(RESULTS)} checks recorded, {n_pass} PASS, {len(RESULTS) - n_pass} FAIL; "
               f"unittest: ran {res.testsRun}, failures {len(res.failures)}, errors {len(res.errors)}, skipped {len(res.skipped)}")
    md = f"# FM-AUDIT-EXPORT v1.2.1 TEST LAB\n\nEnvironment: {env}\n\n{summary}\n\n" + "\n".join(lines) + "\n"
    if errors:
        md += "\n## Errors\n" + "\n".join(f"- {t}: {e}" for t, e in errors) + "\n"
    if res.skipped:
        md += "\n## Skipped\n" + "\n".join(f"- {t}: {why}" for t, why in res.skipped) + "\n"
    (out_dir / "TEST_LAB_RESULTS.md").write_text(md, encoding="utf-8")
    (out_dir / "TEST_LAB_RESULTS.json").write_text(json.dumps({"env": env, "summary": summary, "results": RESULTS,
                                                              "errors": errors}, indent=1, default=str), encoding="utf-8")
    print(md)
    return 0 if res.wasSuccessful() and n_pass == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
