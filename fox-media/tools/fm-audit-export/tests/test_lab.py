#!/usr/bin/env python3
"""FM-AUDIT-EXPORT 1.3 / FM-DELTA-001-R1.2 — TEST LAB.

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
import re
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
import fmae_integrity as I
import fmae_sign as SIG  # noqa: E402
import fmae_scan as S  # noqa: E402
import fmae_fs as FS  # noqa: E402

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


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


UNITTEST_OUT = "......\n----------------------------------------------------------------------\nRan 6 tests in 0.004s\n\nOK\n"


def ev_item(i, commit, inputs, produced="2026-12-21T10:05:00+00:00", output=UNITTEST_OUT, kind="test_output"):
    return {"id": i, "kind": kind, "command": "python3 tests/test_x.py", "commit": commit, "produced_utc": produced,
            "inputs": dict(inputs), "output": output, "output_sha256": sha(output.encode())}


def deep_fixture(tmp: Path):
    """A small exact Git checkout with two files and a real baseline-to-head diff."""
    root = tmp / "deeproot"
    (root / "tool").mkdir(parents=True, exist_ok=True)
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "lab@example.com")
    git(root, "config", "user.name", "lab")
    (root / "tool" / "export.py").write_text("print('v1')\n")
    (root / "tool" / "README.md").write_text("# readme\n")
    git(root, "add", "-A"); git(root, "commit", "-q", "-m", "baseline")
    base = git(root, "rev-parse", "HEAD")
    (root / "tool" / "export.py").write_text("print('v2')\n")
    git(root, "add", "-A"); git(root, "commit", "-q", "-m", "change")
    head = git(root, "rev-parse", "HEAD")
    inputs = {p: sha((root / p).read_bytes()) for p in ("tool/export.py", "tool/README.md")}
    diff = git(root, "diff", "--no-ext-diff", "--no-color", base, head, "--", "tool")
    pkg = {"base_commit": base, "new_commit": head, "snapshot_taken_utc": "2026-12-21T10:00:00+00:00",
           "scope": ["tool"], "inputs": inputs,
           "changes": [{"path": "tool/export.py", "status": "M", "critical": True}],
           "full_sources": {"tool/export.py": "print('v2')\n"}, "checksums": {"tool/export.py": inputs["tool/export.py"]},
           "diff": diff, "evidence": [ev_item("E1", head, inputs)]}
    return root, pkg


def promote(h, audit_id, package_sha, findings, anchor=None):
    """Test helper: caller supplies the externally stored head hash explicitly.
    Promotion itself stays refused by policy (BASELINE_PROMOTION_AUTHORIZED = False, checked in L159);
    these tests check the gate logic, so 'allowed' here means 'eligible'."""
    if anchor is None:
        recs = h.records()
        anchor = recs[-1]["record_hash"] if recs else None
    r = I.can_promote_baseline(h, audit_id, package_sha, findings, expected_history_head_hash=anchor)
    assert r["allowed"] is False  # policy: never allowed before the owner's decision
    return {**r, "allowed": r.get("eligible", False)}


# TEST-ONLY Ed25519 keys, derived from public labels. They protect nothing and are never used outside the lab.
TEST_SEEDS = {a: hashlib.sha256(f"fox-delta-lab-test-key-{a}".encode()).digest() for a in ("CLAUDE", "AUDITOR", "OWNER")}
KEYRING = SIG.Ed25519Keyring([{"actor": a, "key_id": f"lab-{a.lower()}", "public_key": SIG.public_key(sd).hex()}
                              for a, sd in TEST_SEEDS.items()])


def signed_append(h, actor, action, key_actor=None, **kw):
    """Draft the next record, sign it with the (test) key of key_actor (default: actor), append it."""
    ka = key_actor or actor
    draft = h.draft(actor, action, **kw)
    proof = SIG.make_proof(TEST_SEEDS[ka], draft, f"lab-{ka.lower()}")
    return h.append(actor, action, at_utc=draft["at_utc"], actor_proof=proof, **kw)


def TRUST(actor, action, proof, confirmation):
    """Test stand-in for the trusted external actor verifier (1.2.1 design): accepts 'trusted:<ACTOR>'."""
    return proof == f"trusted:{actor}"


def promo_history(tmp: Path, verdict: str, owner_quotes: list, waivers: list = (), sha_pkg: str = "ab" * 32):
    tmp.mkdir(parents=True, exist_ok=True)
    h = I.History(tmp / f"promo_{len(list(tmp.iterdir()))}.jsonl", actor_verifier=KEYRING)
    signed_append(h, "CLAUDE", "package_built", audit_id="A1", package_sha256=sha_pkg)
    signed_append(h, "AUDITOR", "verdict", audit_id="A1", verdict=verdict, package_sha256=sha_pkg, owner_confirmation="cmsg_0123456789ab")
    for q in owner_quotes:
        signed_append(h, "OWNER", "decision", audit_id="A1", package_sha256=sha_pkg, owner_confirmation="cmsg_0123456789cd",
                      data={"quote": q.format(sha12=sha_pkg)})
    for q in waivers:
        signed_append(h, "OWNER", "risk_accepted", audit_id="A1", package_sha256=sha_pkg, owner_confirmation="cmsg_0123456789ef",
                      data={"quote": q.format(sha12=sha_pkg)})
    return h, sha_pkg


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
        self.check("L34", "ffprobe missing -> MP4 still fully parsed by own box walker (FULL), PASS allowed",
                   ("MEDIA_META_CHECKED", "FULL", "PASS"), (f["scan_class"], f["verification"], m["status"]))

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
        self.check("L38", "file changed between snapshot and staging -> FAIL with error",
                   ("FAIL", True), (m["status"], any("changed between snapshot and staging" in e for e in m["errors"])))

    def test_file_disappears(self):
        E.HOOKS["after_inventory"] = lambda src: (self.src / "tests" / "qc.json").unlink()
        code, d, m = self.export()
        self.check("L39", "file deleted between inventory and staging -> FAIL (missing file)",
                   ("FAIL", True), (m["status"], any("missing or replaced" in e for e in m["errors"])))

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
            ok = E.verify_package(d, expected_manifest_sha256=m["manifest_sha256"])
        mj = d / "AUDIT_MANIFEST.json"
        mm = json.loads(mj.read_text())
        mm["status"] = "PASS" if mm["status"] != "PASS" else "FAIL"
        mj.write_text(json.dumps(mm))
        with contextlib.redirect_stdout(io.StringIO()):
            bad = E.verify_package(d)
        self.check("L45", "sealed manifest verifies (with its out-of-band digest); edited manifest -> FAIL", (0, 3), (ok, bad))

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
        A, B = "a" * 64, "b" * 64  # real-format hashes (owner's 1.2.1 fixture fix: placeholders are now INVALID)
        pkg = {"new_commit": self.c1, "inputs": {"scope/a.py": A}, "snapshot_taken_utc": "2026-12-21T10:00:00+00:00"}
        ev = [ev_item("E1", self.c1, {"scope/a.py": A}), ev_item("E2", "0" * 40, {"scope/a.py": A}),
              ev_item("E3", self.c1, {"scope/a.py": B}), ev_item("E4", self.c1, {"scope/a.py": A}, "2026-12-20T09:00:00+00:00")]
        r = I.check_evidence_fresh(pkg, ev)
        self.check("L57", "old commit / old input hash / produced before snapshot -> STALE_EVIDENCE",
                   (["FRESH", "STALE_EVIDENCE", "STALE_EVIDENCE", "STALE_EVIDENCE"], "STALE_EVIDENCE"),
                   ([x["status"] for x in r["items"]], r["status"]))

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
        h = I.History(self.tmp / "history.jsonl", actor_verifier=TRUST)
        h.append("CLAUDE", "package_built", audit_id="A1", commit="c" * 40, package_sha256="p" * 64, actor_proof="trusted:CLAUDE")
        h.append("AUDITOR", "verdict", audit_id="A1", verdict="CONDITIONAL", open_findings=["F-1"], owner_confirmation="cmsg_x",
                 package_sha256="p" * 64, actor_proof="trusted:AUDITOR")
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

    def test_roles(self):
        h = I.History(self.tmp / "h2.jsonl", actor_verifier=TRUST)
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
    def test_deep_rejects_path_traversal(self):
        root, pkg = deep_fixture(self.tmp)
        bad = {**pkg, "inputs": {**pkg["inputs"], "../outside.txt": "a" * 64}}
        r = I.check_deep_complete(bad, root)
        self.check("L137", "DEEP rejects parent traversal in input paths", ("INCOMPLETE", True),
                   (r["status"], any("unsafe input path" in x for x in r["missing"])))

    def test_deep_rejects_symlink_scope_escape(self):
        root, pkg = deep_fixture(self.tmp)
        outside = self.tmp / "outside"; outside.write_text("secret")
        (root / "tool" / "escape").symlink_to(outside)
        r = I.check_deep_complete(pkg, root)
        self.check("L138", "DEEP rejects symlinks inside declared scope", ("INCOMPLETE", True),
                   (r["status"], any("symlink" in x for x in r["missing"])))

    def test_deep_requires_exact_head(self):
        root, pkg = deep_fixture(self.tmp)
        (root / "tool" / "extra.py").write_text("x=1\n")
        git(root, "add", "-A"); git(root, "commit", "-q", "-m", "unexpected head")
        r = I.check_deep_complete(pkg, root)
        self.check("L139", "DEEP rejects checkout whose HEAD differs from package new_commit", ("INCOMPLETE", True),
                   (r["status"], any("checkout HEAD" in x for x in r["mismatch"])))

    def test_deep_rejects_forged_diff(self):
        root, pkg = deep_fixture(self.tmp)
        bad = {**pkg, "diff": "diff --git a/tool/export.py b/tool/export.py\n+path mentioned but content forged\n"}
        r = I.check_deep_complete(bad, root)
        self.check("L140", "DEEP rejects plausible but non-canonical diff text", ("INCOMPLETE", True),
                   (r["status"], any("exact Git diff" in x for x in r["mismatch"])))

    def test_deep_requires_nonempty_scope(self):
        root, pkg = deep_fixture(self.tmp)
        bad = {**pkg, "scope": []}
        r = I.check_deep_complete(bad, root)
        self.check("L141", "DEEP rejects missing/empty scope", ("INCOMPLETE", True),
                   (r["status"], any("non-empty scope" in x for x in r["missing"])))

    def test_deep_rejects_noncanonical_scope(self):
        root, pkg = deep_fixture(self.tmp)
        bad = {**pkg, "scope": ["tool/../tool"]}
        r = I.check_deep_complete(bad, root)
        self.check("L142", "DEEP rejects non-canonical scope path", ("INCOMPLETE", True),
                   (r["status"], any("unsafe or invalid scope" in x for x in r["missing"])))

    def test_incomplete_deep(self):
        root, pkg = deep_fixture(self.tmp)
        a = I.check_deep_complete({**pkg, "full_sources": {}}, root)
        b = I.check_deep_complete(pkg, root)
        self.check("L64", "DEEP without full source of a critical file -> INCOMPLETE; complete real package -> COMPLETE",
                   ("INCOMPLETE", True, "COMPLETE"), (a["status"], any("full source of tool/export.py" in x for x in a["missing"]), b["status"]))

    def test_open_p1_baseline_escalates(self):
        base = {"verdict": "PASS", "findings": [{"id": "F-1", "severity": "P1", "state": "OPEN"}]}
        r = I.required_mode("DELTA", baseline=base, changes=[{"path": "README.md", "lines": 3}])
        self.check("L65", "baseline with open P1 -> DELTA escalated to DEEP", ("DEEP", True),
                   (r["mode"], "open P0/P1 finding in baseline" in r["reasons"]))

    def test_open_p0_blocks_promotion(self):
        h, sha = promo_history(self.tmp, "PASS", ["ACCEPT A1 {sha12}"])
        f = [{"id": "F-0", "severity": "P0", "state": "FIX_CLAIMED"}]
        a = promote(h, "A1", sha, f)["allowed"]
        f[0]["state"] = "VERIFIED_CLOSED"
        b = promote(h, "A1", sha, f)["allowed"]
        h2, _ = promo_history(self.tmp / "x", "PASS", [])
        c = promote(h2, "A1", sha, f)["allowed"]
        self.check("L66", "open P0 blocks promotion; closed P0 + owner ACCEPT token allows; no owner token blocks", (False, True, False), (a, b, c))

    def test_release_event(self):
        r = I.required_mode("DELTA", baseline={"verdict": "PASS"}, changes=[], release_event=True)
        self.check("L67", "merge/deploy/publish -> RELEASE", "RELEASE", r["mode"])



# ================================================================ R1.2 additions (audit remediation)
def cbor(o) -> bytes:
    def head(mt, n):
        if n < 24:
            return bytes([mt << 5 | n])
        for ai, k in ((24, 1), (25, 2), (26, 4), (27, 8)):
            if n < 1 << (8 * k):
                return bytes([mt << 5 | ai]) + n.to_bytes(k, "big")
    if isinstance(o, bool):
        return b"\xf5" if o else b"\xf4"
    if isinstance(o, int):
        return head(0, o) if o >= 0 else head(1, -1 - o)
    if isinstance(o, bytes):
        return head(2, len(o)) + o
    if isinstance(o, str):
        b = o.encode()
        return head(3, len(b)) + b
    if isinstance(o, list):
        return head(4, len(o)) + b"".join(cbor(x) for x in o)
    if isinstance(o, dict):
        return head(5, len(o)) + b"".join(cbor(k) + cbor(v) for k, v in o.items())
    raise TypeError(o)


def box(t: bytes, body: bytes) -> bytes:
    return struct.pack(">I", 8 + len(body)) + t + body


def jumd(label: str, typ: bytes = b"cbor" + b"\x00\x11\x00\x10\x80\x00\x00\xaa\x00\x38\x9b\x71") -> bytes:
    return box(b"jumd", typ + b"\x03" + label.encode() + b"\x00")


def c2pa_store(assertion_cbor: bytes, extra_box: bytes = b"") -> bytes:
    a = box(b"jumb", jumd("c2pa.actions.v2") + box(b"cbor", assertion_cbor) + extra_box)
    m = box(b"jumb", jumd("urn:c2pa:test") + box(b"jumb", jumd("c2pa.assertions") + a))
    return box(b"jumb", jumd("c2pa") + m)


def icc(tags: list) -> bytes:
    """tags: [(sig, body)] -> minimal valid ICC profile."""
    n = len(tags)
    off = 128 + 4 + 12 * n
    table, data = b"", b""
    for sg, body in tags:
        table += struct.pack(">4sII", sg, off + len(data), len(body))
        data += body + b"\x00" * (-len(body) % 4)
    total = off + len(data)
    hdr = struct.pack(">I", total) + b"\x00" * 32 + b"acsp" + b"\x00" * (128 - 40)
    return hdr + struct.pack(">I", n) + table + data


def wav(extra_chunks: bytes = b"") -> bytes:
    fmt = box_le(b"fmt ", struct.pack("<HHIIHH", 1, 1, 8000, 16000, 2, 16))
    data = box_le(b"data", b"\x00\x00" * 100)
    body = b"WAVE" + fmt + extra_chunks + data
    return b"RIFF" + struct.pack("<I", len(body)) + body


def box_le(cid: bytes, body: bytes) -> bytes:
    return cid + struct.pack("<I", len(body)) + body + (b"\x00" if len(body) & 1 else b"")


def tiff_raw(entries: list, extra: bytes = b"") -> bytes:
    """entries: [(tag, type, count, value_bytes)] in IFD0 (little endian); values > 4 bytes go after the IFD."""
    n = len(entries)
    data_off = 8 + 2 + 12 * n + 4
    ifd, data = b"", b""
    for tag, typ, cnt, val in entries:
        if len(val) <= 4:
            ifd += struct.pack("<HHI", tag, typ, cnt) + val.ljust(4, b"\x00")
        else:
            ifd += struct.pack("<HHII", tag, typ, cnt, data_off + len(data)); data += val
    return b"II*\x00" + struct.pack("<I", 8) + struct.pack("<H", n) + ifd + struct.pack("<I", 0) + data + extra


def exif_ifd(entries: list) -> bytes:
    """IFD0 with one EXIF pointer to an EXIF IFD holding `entries`."""
    exif_off = 8 + 2 + 12 + 4
    n = len(entries)
    data_off = exif_off + 2 + 12 * n + 4
    ifd, data = b"", b""
    for tag, typ, cnt, val in entries:
        if len(val) <= 4:
            ifd += struct.pack("<HHI", tag, typ, cnt) + val.ljust(4, b"\x00")
        else:
            ifd += struct.pack("<HHII", tag, typ, cnt, data_off + len(data)); data += val
    ifd0 = struct.pack("<H", 1) + struct.pack("<HHII", 0x8769, 4, 1, exif_off) + struct.pack("<I", 0)
    return b"II*\x00" + struct.pack("<I", 8) + ifd0 + struct.pack("<H", n) + ifd + struct.pack("<I", 0) + data


def jpeg_seg(marker: int, body: bytes) -> bytes:
    return bytes([0xFF, marker]) + struct.pack(">H", len(body) + 2) + body


def jpeg_with(*segs) -> bytes:
    return (b"\xff\xd8" + b"".join(segs) + b"\xff\xda" + struct.pack(">H", 8) + b"\x01\x01\x00\x00\x3f\x00"
            + b"\x12\x34" + b"\xff\xd9")


def find(m, path):
    return [x for x in m["files"] + m["excluded"] if x["path"] == path]


class T7_FsSnapshot(Lab):
    def test_new_file_after_inventory(self):
        E.HOOKS["after_stage"] = lambda s: (self.src / "docs" / "new.md").write_text("late\n")
        code, d, m = self.export()
        self.check("L70", "non-Git: new file created after inventory -> FAIL, listed as added",
                   ("FAIL", True, False), (m["status"], "docs/new.md" in m["fs_snapshot"]["diff"]["added"], m["originals_unchanged"]))

    def test_ignored_file_added(self):
        (self.src / "package" / "__pycache__").mkdir()
        E.HOOKS["after_stage"] = lambda s: (self.src / "package" / "__pycache__" / "x.pyc").write_bytes(b"\x00pyc")
        code, d, m = self.export()
        self.check("L71", "ignored/excluded file (__pycache__/x.pyc) added during export -> FAIL, listed as added",
                   ("FAIL", True), (m["status"], "package/__pycache__/x.pyc" in m["fs_snapshot"]["diff"]["added"]))

    def test_rename_during_export(self):
        E.HOOKS["after_stage"] = lambda s: os.rename(self.src / "tests" / "qc.json", self.src / "tests" / "qc2.json")
        code, d, m = self.export()
        self.check("L72", "rename during export -> FAIL, detected as rename",
                   ("FAIL", [["tests/qc.json", "tests/qc2.json"]]), (m["status"], m["fs_snapshot"]["diff"]["renamed"]))

    def test_excluded_secret_file_deleted(self):
        (self.src / "docs" / ".env").write_text("X=1\n")
        E.HOOKS["after_stage"] = lambda s: (self.src / "docs" / ".env").unlink()
        code, d, m = self.export()
        self.check("L73", "excluded secret-named file (never read) deleted during export -> FAIL, listed as deleted",
                   ("FAIL", ["docs/.env"]), (m["status"], m["fs_snapshot"]["diff"]["deleted"]))

    def test_snapshot_lists_everything(self):
        (self.src / "docs" / ".env").write_text("X=1\n")
        (self.src / "docs" / "tmp.log").write_text("log\n")
        os.symlink("/etc/hostname", self.src / "docs" / "link")
        code, d, m = self.export()
        ents = {e["path"]: e for e in m["fs_snapshot"]["start"]["entries"]}
        self.check("L74", "snapshot records secret-named (not hashed), temp, symlink (target) and dirs",
                   (None, True, "symlink", "dir"),
                   (ents["docs/.env"]["sha256"], bool(ents["docs/tmp.log"]["sha256"]), ents["docs/link"]["type"], ents["docs"]["type"]))

    def test_symlink_swap_file(self):
        outside = self.tmp / "outside.md"
        outside.write_text(f"secret {FAKE_TOKEN}\n")

        def swap(src):
            t = src / "docs" / "README.md"
            t.unlink(); os.symlink(outside, t)
        E.HOOKS["after_inventory"] = swap
        code, d, m = self.export()
        leaked = False
        for z in d.glob("*.zip"):
            with zipfile.ZipFile(z) as zz:
                leaked |= any(FAKE_TOKEN.encode() in zz.read(n) for n in zz.namelist())
        self.check("L75", "file replaced by symlink between inventory and staging -> FAIL, target never read/packed",
                   ("FAIL", True, False), (m["status"], any("docs/README.md" in e and "replaced" in e for e in m["errors"]), leaked))

    def test_symlink_swap_dir(self):
        outdir = self.tmp / "outdir"
        outdir.mkdir()
        (outdir / "README.md").write_text(f"secret {FAKE_TOKEN}\n")

        def swap(src):
            os.rename(src / "docs", self.tmp / "docs_moved"); os.symlink(outdir, src / "docs")
        E.HOOKS["after_inventory"] = swap
        code, d, m = self.export()
        self.check("L76", "directory replaced by symlink between inventory and staging -> FAIL (component not followed)",
                   ("FAIL", True), (m["status"], any("docs/README.md" in e and "replaced" in e for e in m["errors"])))

    def test_unstable_inode_filesystem(self):
        real = FS.inode_stable
        FS.inode_stable = lambda path: False
        try:
            code, d, m = self.export()
            clean = (m["status"], m["fs_snapshot"]["start"]["inode_identity_used"])
            t = self.src / "docs" / "README.md"
            st = t.stat()

            def change(src):
                with open(t, "r+b") as f:
                    f.write(b"# Dem0")
                os.utime(t, ns=(st.st_atime_ns, st.st_mtime_ns))
            E.HOOKS["after_inventory"] = change
            self.out = self.tmp / "out2"
            code2, d2, m2 = self.export()
            E.HOOKS.clear()
            outside = self.tmp / "o.md"; outside.write_text("x\n")
            E.HOOKS["after_inventory"] = lambda src: ((src / "tests" / "qc.json").unlink(), os.symlink(outside, src / "tests" / "qc.json"))
            self.out = self.tmp / "out3"
            code3, d3, m3 = self.export()
        finally:
            FS.inode_stable = real
        self.check("L124", "FUSE-like fs (inode numbers not trusted): clean run PASS; in-place change and symlink swap still FAIL",
                   (("PASS", False), "FAIL", "FAIL"), (clean, m2["status"], m3["status"]))

    def test_fuse_detection(self):
        pf = Path("/mnt/project-files")
        if not pf.exists():
            self.skipTest("no project-files mount here")
        self.check("L125", "fs type detection: project-files mount is FUSE (inodes not trusted), /tmp is not",
                   (False, True), (FS.inode_stable(pf), FS.inode_stable(tempfile.gettempdir())))


class T8_Verify(Lab):
    def _verify(self, d, digest=None):
        buf = io.StringIO()
        rc = E.verify_package(d, out=lambda x: buf.write(x + "\n"), expected_manifest_sha256=digest)
        return rc, buf.getvalue()

    def test_incomplete_manifest(self):
        (self.src / "docs" / "img.heic").write_bytes(b"\x00\x00\x00\x18ftypheic")
        code, d, m = self.export("--strict")
        rc, txt = self._verify(d)
        self.check("L77", "INCOMPLETE package passed to --verify -> integrity PASS but not eligible, exit 4",
                   ("INCOMPLETE", 4, True, True), (m["status"], rc, "INTEGRITY: PASS" in txt, "ELIGIBLE FOR AUDIT REVIEW: NO" in txt))

    def test_fail_manifest(self):
        E.HOOKS["after_stage"] = lambda s: (self.src / "docs" / "new.md").write_text("late\n")
        code, d, m = self.export()
        rc, txt = self._verify(d)
        self.check("L78", "FAIL package passed to --verify -> exit 4 (integrity is not acceptance)", (4, True), (rc, "INTEGRITY: PASS" in txt))

    def test_missing_sidecar(self):
        code, d, m = self.export()
        (d / "AUDIT_MANIFEST.sha256").unlink()
        rc, txt = self._verify(d)
        self.check("L79", "missing AUDIT_MANIFEST.sha256 -> integrity FAIL", (3, True), (rc, "missing (required)" in txt))

    def test_summary_changed(self):
        code, d, m = self.export()
        (d / "AUDIT_SUMMARY.md").write_text("# forged summary\n")
        rc, txt = self._verify(d)
        self.check("L80", "edited AUDIT_SUMMARY.md -> integrity FAIL", 3, rc)

    def test_extra_file(self):
        code, d, m = self.export()
        (d / "EXTRA_notes.txt").write_text("x")
        (d / "sub").mkdir(); (d / "sub" / "y.bin").write_bytes(b"y")
        rc, txt = self._verify(d)
        self.check("L81", "unmanifested files in package folder -> integrity FAIL, all listed",
                   (3, True, True), (rc, "EXTRA_notes.txt" in txt, "sub/y.bin" in txt))

    def test_clean_verify_exit0(self):
        code, d, m = self.export()
        rc, txt = self._verify(d, m["manifest_sha256"])
        self.check("L82", "clean PASS package with matching out-of-band digest -> --verify exit 0, integrity PASS, eligible YES",
                   (0, True, True), (rc, "INTEGRITY: PASS" in txt, "ELIGIBLE FOR AUDIT REVIEW: YES" in txt))

    def _split_pkg(self):
        idat = chunk(b"IDAT", zlib.compress(os.urandom(1500 * 1024), 0))
        data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0)) + idat + chunk(b"IEND", b""))
        (self.src / "docs" / "big.png").write_bytes(data)
        cfg = json.loads(self.cfg_path.read_text()); cfg["split_chunk_mb"] = 0.5
        self.cfg_path.write_text(json.dumps(cfg))
        code, d, m = self.export("--max-mb", "1", "--oversize", "split_bytes")
        return d, m

    def test_split_ok(self):
        d, m = self._split_pkg()
        rc, txt = self._verify(d, m["manifest_sha256"])
        sp = [a for a in m["archives"] if a["delivery"] == "split"]
        self.check("L83", "split archive: parts verified and reassembled by --verify", (1, True, 1), (len(sp), len(sp[0]["parts"]) >= 3, rc))

    def test_split_corrupted(self):
        d, m = self._split_pkg()
        part = sorted(d.glob("*.zip.0*"))[1]
        b = bytearray(part.read_bytes()); b[100] ^= 0x01; part.write_bytes(bytes(b))
        rc, txt = self._verify(d)
        self.check("L84", "corrupted split part -> integrity FAIL, reassembly mismatch reported",
                   (3, True, True), (rc, "changed" in txt, "reassembled archive does not match" in txt))

    def test_split_missing(self):
        d, m = self._split_pkg()
        sorted(d.glob("*.zip.0*"))[-1].unlink()
        rc, txt = self._verify(d)
        self.check("L85", "missing split part -> integrity FAIL", (3, True), (rc, "missing" in txt))

    def test_member_record_forged(self):
        code, d, m = self.export()
        mm = json.loads((d / "AUDIT_MANIFEST.json").read_text())
        mm["archives"][0]["members"][0]["sha256"] = "0" * 64
        I.seal_manifest(mm)
        (d / "AUDIT_MANIFEST.json").write_text(json.dumps(mm))
        rc, txt = self._verify(d)
        self.check("L86", "manifest re-sealed with a forged member hash -> integrity FAIL (sidecar + member/file mismatch)", 3, rc)

    def test_inplace_change_same_size_mtime(self):
        t = self.src / "docs" / "README.md"
        st = t.stat()

        def change(src):
            with open(t, "r+b") as f:
                f.write(b"# Dem0")  # same length, same inode
            os.utime(t, ns=(st.st_atime_ns, st.st_mtime_ns))
        E.HOOKS["after_inventory"] = change
        code, d, m = self.export()
        self.check("L122", "content changed in place with size+mtime restored -> ctime or staged hash detects it, FAIL",
                   ("FAIL", True), (m["status"], any("changed" in e for e in m["errors"])))

    def test_inplace_change_fuse_ctime(self):
        """On rclone FUSE (the real project-files mount) ctime == mtime, so restoring mtime hides ctime too.
        There the staged content hash vs snapshot hash is the only guard; this keeps that gate tested (mutant G06)."""
        t = self.src / "docs" / "README.md"
        st = t.stat()

        def change(src):
            with open(t, "r+b") as f:
                f.write(b"# Dem0")
            os.utime(t, ns=(st.st_atime_ns, st.st_mtime_ns))
        E.HOOKS["after_inventory"] = change
        real_sig = FS.sig
        FS.sig = lambda s: {**real_sig(s), "ctime_ns": s.st_mtime_ns}
        try:
            code, d, m = self.export()
        finally:
            FS.sig = real_sig
        self.check("L148", "same in-place change with FUSE-like ctime (= mtime) -> caught by staged content hash, FAIL",
                   ("FAIL", True), (m["status"], any("changed while being staged" in e for e in m["errors"])))

    def test_file_record_forged_with_sidecar(self):
        code, d, m = self.export()
        mm = json.loads((d / "AUDIT_MANIFEST.json").read_text())
        f = [x for x in mm["files"] if x["status"] == "included"][0]
        f["sha256"] = "0" * 64
        E.finish(d, mm)  # attacker re-seals AND rewrites sidecar + summary consistently
        buf = io.StringIO()
        rc = E.verify_package(d, out=lambda x: buf.write(x + "\n"))
        self.check("L123", "file record forged, manifest re-sealed, sidecar rewritten -> FAIL by member/file cross-check",
                   (3, True), (rc, "member hash/size differs from the file record" in buf.getvalue()))


class T9_Metadata(Lab):
    def test_png_ztxt_unused_data(self):
        z = zlib.compress(b"hello") + b"hidden " + FAKE_TOKEN.encode()
        r = self.classify("a.png", png(chunk(b"zTXt", b"Comment\x00\x00" + z)))
        self.check("L87", "PNG zTXt with unused data after the zlib stream -> UNVERIFIED", ("UNVERIFIED", True), (r[0], "unused data" in r[2]))

    def test_png_c2pa_clean(self):
        st = c2pa_store(cbor({"actions": [{"action": "c2pa.opened"}]}))
        r = self.classify("a.png", png(chunk(b"caBX", st)))
        self.check("L88", "PNG with clean C2PA store (caBX) -> parsed, FULL", ("MEDIA_META_CHECKED", []), cls_rule(r))

    def test_png_c2pa_secret(self):
        st = c2pa_store(cbor({"actions": [{"action": "c2pa.opened", "softwareAgent": f"by {FAKE_MAIL}"}]}))
        r = self.classify("a.png", png(chunk(b"caBX", st)))
        self.check("L89", "e-mail inside C2PA CBOR assertion is found", ("MEDIA_META_CHECKED", ["email_address"]), cls_rule(r))

    def test_png_c2pa_compressed_box(self):
        st = c2pa_store(cbor({"a": 1}), box(b"brob", b"\x00" * 20))
        r = self.classify("a.png", png(chunk(b"caBX", st)))
        self.check("L90", "C2PA with a compressed (brob) box that is not inspected -> PARTIAL/NONE",
                   ("MEDIA_META_PARTIAL", "NONE", True), (r[0], S.LEVEL[r[0]], "brob" in r[2]))

    def test_png_private_chunk(self):
        r = self.classify("a.png", png(chunk(b"prVt", b"anything")))
        self.check("L91", "PNG with unknown private chunk -> PARTIAL (never FULL)", ("MEDIA_META_PARTIAL", True), (r[0], "prVt" in r[2]))

    def test_png_iccp(self):
        prof = icc([(b"desc", b"desc\x00\x00\x00\x00" + struct.pack(">I", 6) + b"sRGB\x00\x00" + b"\x00" * 8),
                    (b"cprt", b"text\x00\x00\x00\x00" + f"(c) {FAKE_MAIL}".encode())])
        r = self.classify("a.png", png(chunk(b"iCCP", b"prof\x00\x00" + zlib.compress(prof))))
        self.check("L92", "PNG iCCP profile parsed; e-mail in ICC text tag found", ("MEDIA_META_CHECKED", ["email_address"]), cls_rule(r))

    def test_jpeg_app13(self):
        r = self.classify("a.jpg", jpeg_with(jpeg_seg(0xED, b"Photoshop 3.0\x008BIM\x04\x04\x00\x00\x00\x00\x00\x00")))
        self.check("L93", "JPEG with APP13 (IPTC) that is not parsed -> PARTIAL/NONE", ("MEDIA_META_PARTIAL", "NONE"), (r[0], S.LEVEL[r[0]]))

    def test_jpeg_makernote(self):
        t = exif_ifd([(0x927C, 7, 16, b"VENDORBLOB123456")])
        r = self.classify("a.jpg", jpeg_with(jpeg_seg(0xE1, b"Exif\x00\x00" + t)))
        self.check("L94", "JPEG EXIF MakerNote (vendor binary) -> PARTIAL, listed as not inspected",
                   ("MEDIA_META_PARTIAL", True), (r[0], "MakerNote" in r[2]))

    def test_jpeg_icc_incomplete(self):
        prof = icc([(b"desc", b"desc\x00\x00\x00\x00" + struct.pack(">I", 5) + b"sRGB\x00" + b"\x00" * 8)])
        seg = jpeg_seg(0xE2, b"ICC_PROFILE\x00" + bytes([1, 2]) + prof[:60])  # chunk 1 of 2, chunk 2 missing
        r = self.classify("a.jpg", jpeg_with(seg))
        self.check("L95", "JPEG ICC profile split in 2 chunks, one missing -> UNVERIFIED", ("UNVERIFIED", True), (r[0], "incomplete" in r[2]))

    def test_jpeg_thumbnail_checked(self):
        thumb = jpeg(com=f"t {FAKE_TOKEN}")
        ifd0 = struct.pack("<H", 0) + struct.pack("<I", 26)  # IFD0 empty, next -> IFD1 at 26
        ifd1_off = 8 + len(ifd0)
        data_off = ifd1_off + 2 + 24 + 4
        ifd1 = struct.pack("<H", 2) + struct.pack("<HHII", 0x0201, 4, 1, data_off) + struct.pack("<HHII", 0x0202, 4, 1, len(thumb)) + struct.pack("<I", 0)
        t = b"II*\x00" + struct.pack("<I", 8) + struct.pack("<H", 0) + struct.pack("<I", ifd1_off) + ifd1 + thumb
        r = self.classify("a.jpg", jpeg_with(jpeg_seg(0xE1, b"Exif\x00\x00" + t)))
        self.check("L96", "token inside the EXIF IFD1 JPEG thumbnail is found", ["github_token"], cls_rule(r)[1])

    def test_webp_icc_unknown_tag(self):
        prof = icc([(b"zzzz", b"wxyz\x00\x00\x00\x00abcd")])
        r = self.classify("a.webp", webp_chunks([(b"ICCP", prof)]))
        self.check("L97", "WEBP ICC profile with unknown tag type -> PARTIAL/NONE", ("MEDIA_META_PARTIAL", True), (r[0], "ICC tag type" in r[2]))

    def test_webp_c2pa_secret(self):
        st = c2pa_store(cbor({"x": f"key {FAKE_TOKEN}"}))
        r = self.classify("a.webp", webp_chunks([(b"C2PA", st)]))
        self.check("L98", "WEBP C2PA chunk parsed; token found", ("MEDIA_META_CHECKED", ["github_token"]), cls_rule(r))

    def test_exif_xp_odd(self):
        t = tiff_raw([(0x9C9D, 1, 5, b"A\x00B\x00C")])
        r = self.classify("a.jpg", jpeg_with(jpeg_seg(0xE1, b"Exif\x00\x00" + t)))
        self.check("L99", "EXIF XPAuthor UTF-16 with odd length -> UNVERIFIED", ("UNVERIFIED", True), (r[0], "odd length" in r[2]))

    def test_exif_xp_bad_surrogate(self):
        t = tiff_raw([(0x9C9D, 1, 6, b"A\x00\x00\xd8B\x00")])
        r = self.classify("a.jpg", jpeg_with(jpeg_seg(0xE1, b"Exif\x00\x00" + t)))
        self.check("L100", "EXIF XPAuthor with unpaired UTF-16 surrogate -> UNVERIFIED", ("UNVERIFIED", True), (r[0], "invalid UTF-16" in r[2]))

    def test_exif_usercomment_unicode(self):
        val = b"UNICODE\x00" + f"mail {FAKE_MAIL}".encode("utf-16-le")
        t = exif_ifd([(0x9286, 7, len(val), val)])
        r = self.classify("a.jpg", jpeg_with(jpeg_seg(0xE1, b"Exif\x00\x00" + t)))
        self.check("L101", "EXIF UserComment in UTF-16 decoded strictly; e-mail found", ("MEDIA_META_CHECKED", ["email_address"]), cls_rule(r))

    def test_exif_usercomment_bad(self):
        val = b"UNICODE\x00" + b"A\x00\x00\xdc"
        t = exif_ifd([(0x9286, 7, len(val), val)])
        r = self.classify("a.jpg", jpeg_with(jpeg_seg(0xE1, b"Exif\x00\x00" + t)))
        self.check("L102", "EXIF UserComment with invalid UTF-16 -> UNVERIFIED", "UNVERIFIED", r[0])

    def test_exif_any_ascii_tag(self):
        t = tiff_raw([(0x9999, 2, len(FAKE_TOKEN) + 1, FAKE_TOKEN.encode() + b"\x00")])
        r = self.classify("a.jpg", jpeg_with(jpeg_seg(0xE1, b"Exif\x00\x00" + t)))
        self.check("L103", "token in an unknown EXIF ASCII tag is found (all ASCII values scanned)", ["github_token"], cls_rule(r)[1])

    def test_wav_info(self):
        info = box_le(b"LIST", b"INFO" + box_le(b"IART", f"{FAKE_MAIL}\x00".encode()))
        self.check("L104", "WAV LIST/INFO e-mail found", ("MEDIA_META_CHECKED", ["email_address"]), cls_rule(self.classify("a.wav", wav(info))))

    def test_wav_unknown_chunk(self):
        r = self.classify("a.wav", wav(box_le(b"zzzz", b"opaque")))
        self.check("L105", "WAV with unknown chunk -> PARTIAL/NONE", ("MEDIA_META_PARTIAL", True), (r[0], "zzzz" in r[2]))

    @unittest.skipUnless(HAS_FFMPEG, "ffmpeg needed")
    def test_mp4_ilst_no_ffprobe(self):
        p = self.tmp / "c.mp4"
        make_video(p, seconds=1, comment=f"key {FAKE_TOKEN}", rate="300k")
        real = shutil.which
        S.shutil.which = lambda n: None if n == "ffprobe" else real(n)
        try:
            r = S.classify_and_scan(p, "c.mp4", self.cfg, [])
        finally:
            S.shutil.which = real
        self.check("L106", "MP4 ilst comment with token found by own walker without ffprobe", ("MEDIA_META_CHECKED", ["github_token"]), cls_rule(r))

    @unittest.skipUnless(HAS_FFMPEG, "ffmpeg needed")
    def test_mp4_unknown_uuid(self):
        p = self.tmp / "u.mp4"
        make_video(p, seconds=1, rate="300k")
        with open(p, "ab") as f:
            f.write(box(b"uuid", bytes(range(16)) + b"opaque payload"))
        r = S.classify_and_scan(p, "u.mp4", self.cfg, [])
        self.check("L107", "MP4 with unknown uuid box -> PARTIAL/NONE", ("MEDIA_META_PARTIAL", True), (r[0], "uuid" in r[2]))

    @unittest.skipUnless(HAS_FFMPEG, "ffmpeg needed")
    def test_mp4_c2pa_secret(self):
        p = self.tmp / "k.mp4"
        make_video(p, seconds=1, rate="300k")
        st = c2pa_store(cbor({"x": f"by {FAKE_MAIL}"}))
        with open(p, "ab") as f:
            f.write(box(b"uuid", bytes.fromhex("d8fec3d61b0e483c92975828877ec481") + b"\x00\x00\x00\x00manifest\x00" + b"\x00" * 8 + st))
        r = S.classify_and_scan(p, "k.mp4", self.cfg, [])
        self.check("L108", "MP4 C2PA uuid box parsed; e-mail found", ("MEDIA_META_CHECKED", ["email_address"]), cls_rule(r))

    @unittest.skipUnless(HAS_FFMPEG, "ffmpeg needed")
    def test_mkv_never_full(self):
        p = self.tmp / "v.mkv"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=64x64:rate=5:duration=1",
                        "-c:v", "libx264", str(p)], check=True)
        a = S.classify_and_scan(p, "v.mkv", self.cfg, [])[0]
        real = shutil.which
        S.shutil.which = lambda n: None if n == "ffprobe" else real(n)
        try:
            b = S.classify_and_scan(p, "v.mkv", self.cfg, [])[0]
        finally:
            S.shutil.which = real
        self.check("L109", "MKV (no own parser): ffprobe tags only -> PARTIAL; without ffprobe -> UNCHECKED; never FULL",
                   ("MEDIA_META_PARTIAL", "MEDIA_META_UNCHECKED"), (a, b))


def webp_chunks(chs: list) -> bytes:
    def ch(f, d):
        return f + struct.pack("<I", len(d)) + d + (b"\x00" if len(d) & 1 else b"")
    body = b"WEBP" + ch(b"VP8L", b"\x2f\x00\x00\x00\x00") + b"".join(ch(f, d) for f, d in chs)
    return b"RIFF" + struct.pack("<I", len(body)) + body


class T10_EvidenceParts(Lab):
    def test_empty_evidence(self):
        root, pkg = deep_fixture(self.tmp)
        r = I.check_evidence_fresh(pkg, [])
        dd = I.check_deep_complete({**pkg, "evidence": []}, root)
        self.check("L110", "empty evidence list -> MISSING; DEEP -> INCOMPLETE", ("MISSING", "INCOMPLETE"), (r["status"], dd["status"]))

    def test_incomplete_coverage(self):
        root, pkg = deep_fixture(self.tmp)
        ev = ev_item("E1", pkg["new_commit"], {"tool/export.py": pkg["inputs"]["tool/export.py"]})
        r = I.check_evidence_fresh(pkg, [ev])
        (root / "tool" / "unlisted.py").write_text("x = 1\n")
        dd = I.check_deep_complete(pkg, root)
        self.check("L111", "evidence covering 1 of 2 inputs -> STALE_EVIDENCE; unlisted file in scope -> DEEP INCOMPLETE",
                   ("STALE_EVIDENCE", True, "INCOMPLETE", True),
                   (r["status"], "incomplete input coverage" in r["items"][0]["why"][0], dd["status"],
                    any("incomplete input coverage" in x for x in dd["missing"])))

    def test_fabricated_checksums(self):
        root, pkg = deep_fixture(self.tmp)
        fake = {**pkg, "checksums": {"tool/export.py": "f" * 64}, "inputs": {**pkg["inputs"], "tool/README.md": "e" * 64}}
        fake["evidence"] = [ev_item("E1", pkg["new_commit"], fake["inputs"])]
        dd = I.check_deep_complete(fake, root)
        self.check("L112", "fabricated checksum + fabricated input hash -> DEEP INCOMPLETE with both mismatches",
                   ("INCOMPLETE", 2), (dd["status"], len(dd["mismatch"])))

    def test_fake_full_source(self):
        root, pkg = deep_fixture(self.tmp)
        dd = I.check_deep_complete({**pkg, "full_sources": {"tool/export.py": "print('something else')\n"}}, root)
        self.check("L113", "full source that is not the real file -> DEEP INCOMPLETE", ("INCOMPLETE", True),
                   (dd["status"], any("not the real file content" in x for x in dd["mismatch"])))

    def test_placeholder_output(self):
        root, pkg = deep_fixture(self.tmp)
        out = []
        for text in ("all tests passed", "OK", "<test output here>", "PASS"):
            r = I.check_evidence_fresh(pkg, [ev_item("E1", pkg["new_commit"], pkg["inputs"], output=text)])
            out.append(r["status"])
        bad_hash = ev_item("E2", pkg["new_commit"], pkg["inputs"]); bad_hash["output_sha256"] = "0" * 64
        out.append(I.check_evidence_fresh(pkg, [bad_hash])["status"])
        self.check("L114", "placeholder strings or wrong output hash as proof of execution -> INVALID", ["INVALID"] * 5, out)

    def test_real_evidence_fresh(self):
        root, pkg = deep_fixture(self.tmp)
        self.check("L115", "real runner output, all inputs, right commit, after snapshot -> FRESH; DEEP COMPLETE",
                   ("FRESH", "COMPLETE"), (I.check_evidence_fresh(pkg, pkg["evidence"])["status"], I.check_deep_complete(pkg, root)["status"]))

    def _parts(self):
        text = "# T\n" + "".join(f"## S{i}\n" + ("text line\n" * 400) for i in range(5))
        return I.split_parts("PKG-9", text, cap=12000)

    def _rehead(self, p, i, n):
        return re.sub(r"^ЧАСТЬ \d+ ИЗ \d+", f"ЧАСТЬ {i} ИЗ {n}", p)

    def test_part_index_out_of_range(self):
        parts = self._parts()
        n = len(parts)
        bad = parts[:-1] + [self._rehead(parts[-1], n + 1, n)]
        r1 = I.verify_parts(bad)
        zero = [self._rehead(parts[0], 0, n)] + parts[1:]
        r2 = I.verify_parts(zero)
        self.check("L116", "part index > count or index 0 -> FAIL (invalid part index/count)",
                   ("FAIL", True, "FAIL", True), (r1["status"], any("invalid part index" in e for e in r1["errors"]),
                                                  r2["status"], any("invalid part index" in e for e in r2["errors"])))

    def test_part_count_mismatch(self):
        parts = self._parts()
        n = len(parts)
        forged = [self._rehead(p, i, n - 1) for i, p in enumerate(parts, 1)]
        r = I.verify_parts(forged)
        self.check("L117", f"{n} parts all declaring 'of {n - 1}' (bodies intact) -> FAIL", ("FAIL", True),
                   (r["status"], any("parts supplied but headers declare" in e or "invalid part index" in e for e in r["errors"])))


class T11_Baseline(Lab):
    def test_conditional_without_acceptance(self):
        h, sha_p = promo_history(self.tmp / "a", "CONDITIONAL", [])
        a = promote(h, "A1", sha_p, [])["allowed"]
        h, _ = promo_history(self.tmp / "b", "CONDITIONAL", ["ACCEPT A1 {sha12}"])
        b = promote(h, "A1", sha_p, [])["allowed"]
        h, _ = promo_history(self.tmp / "c", "CONDITIONAL", ["ACCEPT-CONDITIONAL A1 0123456789ab"])
        c = promote(h, "A1", sha_p, [])["allowed"]
        h, _ = promo_history(self.tmp / "d", "CONDITIONAL", ["ACCEPT-CONDITIONAL A1 {sha12}"])
        d = promote(h, "A1", sha_p, [])["allowed"]
        self.check("L118", "CONDITIONAL: no owner text / plain ACCEPT / token for other package -> blocked; exact token -> allowed",
                   (False, False, False, True), (a, b, c, d))

    def test_full_token_for_other_package(self):
        other = "cd" * 32  # well-formed full SHA-256, but of another package
        h, sha_p = promo_history(self.tmp / "o1", "PASS", [f"ACCEPT A1 {other}"])
        a = promote(h, "A1", sha_p, [])["allowed"]
        h, _ = promo_history(self.tmp / "o2", "CONDITIONAL", [f"ACCEPT-CONDITIONAL A1 {other}"])
        b = promote(h, "A1", sha_p, [])["allowed"]
        self.check("L149", "well-formed full-SHA owner token for another package -> promotion blocked (PASS and CONDITIONAL)",
                   (False, False), (a, b))

    def test_accepted_risk_needs_waiver(self):
        f = [{"id": "F-7", "severity": "P1", "state": "ACCEPTED_RISK"}]
        h, sha_p = promo_history(self.tmp / "e", "PASS", ["ACCEPT A1 {sha12}"])
        a = promote(h, "A1", sha_p, f)["allowed"]
        h, _ = promo_history(self.tmp / "f", "PASS", ["ACCEPT A1 {sha12}"], ["WAIVER F-7 A1 {sha12}"])
        b = promote(h, "A1", sha_p, f)["allowed"]
        f0 = [{"id": "F-0", "severity": "P0", "state": "ACCEPTED_RISK"}]
        h, _ = promo_history(self.tmp / "g", "PASS", ["ACCEPT A1 {sha12}"], ["WAIVER F-0 A1 {sha12}"])
        c = promote(h, "A1", sha_p, f0)["allowed"]
        self.check("L119", "ACCEPTED_RISK P1 without owner WAIVER blocked, with WAIVER allowed; P0 never waivable",
                   (False, True, False), (a, b, c))

    def test_forged_owner_record(self):
        h, sha_p = promo_history(self.tmp / "h", "PASS", [])
        signed_append(h, "OWNER", "decision", audit_id="A1", package_sha256=sha_p, owner_confirmation="ok",
                      data={"quote": f"ACCEPT A1 {sha_p}"})
        a = promote(h, "A1", sha_p, [])["allowed"]
        old_anchor = h.records()[-1]["record_hash"]
        lines = h.path.read_text().splitlines()
        r = json.loads(lines[1]); r["verdict"] = "PASS"; r["package_sha256"] = "cd" * 32; lines[1] = json.dumps(r)
        h.path.write_text("\n".join(lines) + "\n")
        b = promote(h, "A1", sha_p, [], anchor=old_anchor)["allowed"]
        self.check("L120", "owner record without a chat message reference ignored; tampered history blocks promotion",
                   (False, False), (a, b))

    def test_required_mode_waiver(self):
        base = {"verdict": "PASS", "findings": [{"id": "F-1", "severity": "P1", "state": "ACCEPTED_RISK"}]}
        a = I.required_mode("DELTA", baseline=base, changes=[])["mode"]
        b = I.required_mode("DELTA", baseline=base, changes=[], accepted_risks={"F-1"})["mode"]
        self.check("L121", "ACCEPTED_RISK P1 counts as open (DEEP) unless a verified waiver is passed", ("DEEP", "DELTA"), (a, b))



class T12_OwnerHardening(Lab):
    """Checks from the owner's commit 5518428 (FOX DELTA 1.2.1), renumbered: L70->L126, L71->L128, L72->L129, L73->L133, L74->L130, L75->L135, L76->L136 (from 1e834b5); L127, L131, L132, L134 extend them."""

    def test_history_refuses_unverified_actor(self):
        h = I.History(self.tmp / "untrusted.jsonl")
        out = []
        try:
            h.append("OWNER", "baseline_promoted", audit_id="A1", owner_confirmation="looks-valid"); out.append("allowed")
        except PermissionError:
            out.append("refused")
        h2 = I.History(self.tmp / "t2.jsonl", actor_verifier=TRUST)
        try:
            h2.append("OWNER", "decision", audit_id="A1", owner_confirmation="cmsg_0123456789ab", actor_proof="trusted:CLAUDE"); out.append("allowed")
        except PermissionError:
            out.append("refused")
        self.check("L126", "OWNER label without trusted verifier, or with another actor's proof -> refused", ["refused", "refused"], out)

    def test_history_without_verifier_blocks_promotion(self):
        h, sha_p = promo_history(self.tmp / "nv", "PASS", ["ACCEPT A1 {sha12}"])
        ok = promote(h, "A1", sha_p, [])["allowed"]
        h_noverify = I.History(h.path)  # same file, no trusted verifier
        nv = promote(h_noverify, "A1", sha_p, [])["allowed"]
        self.check("L127", "same history re-opened without a trusted actor_verifier -> promotion blocked", (True, False), (ok, nv))

    def test_evidence_requires_all_package_inputs(self):
        pkg = {"new_commit": "c" * 40, "inputs": {"a.py": "a" * 64, "b.py": "b" * 64},
               "snapshot_taken_utc": "2026-12-21T10:00:00+00:00"}
        r = I.check_evidence_fresh(pkg, [ev_item("E1", "c" * 40, {"a.py": "a" * 64})])
        self.check("L128", "evidence missing one required package input -> STALE_EVIDENCE",
                   ("STALE_EVIDENCE", True), (r["status"], any("b.py" in x for x in r["items"][0]["why"])))

    def test_jpeg_eoi_before_scan_is_unverified(self):
        r = self.classify("early.jpg", b"\xff\xd8\xff\xd9" + FAKE_TOKEN.encode())
        self.check("L129", "JPEG EOI before SOS with appended bytes -> UNVERIFIED", "UNVERIFIED", r[0])

    def test_png_rejects_invalid_ihdr_length(self):
        bad = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", b"bad") + chunk(b"IDAT", zlib.compress(b"\x00\x00")) + chunk(b"IEND", b"")
        noidat = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0)) + chunk(b"IEND", b"")
        self.check("L130", "PNG with non-13-byte IHDR, or without IDAT -> UNVERIFIED",
                   ("UNVERIFIED", "UNVERIFIED"), (self.classify("bad-ihdr.png", bad)[0], self.classify("noidat.png", noidat)[0]))

    def test_webp_nonzero_padding(self):
        body = b"WEBP" + b"VP8L" + struct.pack("<I", 5) + b"\x2f\x00\x00\x00\x00" + b"\x01"
        data = b"RIFF" + struct.pack("<I", len(body)) + body
        self.check("L131", "WEBP chunk with non-zero padding byte -> UNVERIFIED", "UNVERIFIED", self.classify("p.webp", data)[0])

    def test_history_forged_proof_rehashed_is_broken(self):
        h, sha_p = promo_history(self.tmp / "fp", "PASS", ["ACCEPT A1 {sha12}"])
        recs = h.records()
        last = recs[-1]
        last["actor_proof"] = "trusted:CLAUDE"  # someone with file access rewrites the owner's proof and re-hashes the chain
        body = {x: y for x, y in last.items() if x != "record_hash"}
        last["record_hash"] = I.sha256_bytes(I.canonical_json(body))
        h.path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in recs), encoding="utf-8")
        v = I.History(h.path, actor_verifier=KEYRING).verify()
        self.check("L134", "OWNER record with a forged proof and a recomputed hash chain -> history BROKEN on re-verification",
                   ("BROKEN", True), (v["status"], any("re-verification" in e for e in v["errors"])))

    def test_evidence_rejects_invalid_hash_format(self):
        pkg = {"new_commit": "c" * 40, "inputs": {"a.py": "not-a-sha256"}, "snapshot_taken_utc": "2026-12-21T10:00:00+00:00"}
        r = I.check_evidence_fresh(pkg, [ev_item("E1", "c" * 40, {"a.py": "not-a-sha256"})])
        pkg2 = {"new_commit": "HEAD", "inputs": {"a.py": "a" * 64}, "snapshot_taken_utc": "2026-12-21T10:00:00+00:00"}
        r2 = I.check_evidence_fresh(pkg2, [ev_item("E1", "HEAD", {"a.py": "a" * 64})])
        self.check("L135", "matching placeholder input hashes, or a non-hex package commit -> INVALID (never FRESH)",
                   ("INVALID", "INVALID"), (r["status"], r2["status"]))

    def test_history_noncanonical_json_is_broken_not_crash(self):
        h, _ = promo_history(self.tmp / "nan", "PASS", [])
        lines = h.path.read_text().splitlines()
        rec = json.loads(lines[0]); rec["data"] = {"not_json_number": float("nan")}
        lines[0] = json.dumps(rec, sort_keys=True)
        h.path.write_text("\n".join(lines) + "\n")
        try:
            st = I.History(h.path, actor_verifier=KEYRING).verify()["status"]
        except Exception as e:
            st = f"crash {type(e).__name__}"
        self.check("L136", "non-finite JSON value in a history record -> BROKEN without exception", "BROKEN", st)

    def test_zlib_metadata_rejects_trailing_stream_bytes(self):
        try:
            S._bounded_inflate(zlib.compress(b"safe metadata") + b"TRAILING", 1024); result = "accepted"
        except S.Malformed:
            result = "rejected"
        self.check("L133", "compressed metadata with trailing stream bytes is rejected (function level)", "rejected", result)

    def test_verify_rejects_symlinked_archive(self):
        code, d, m = self.export()
        z = d / "LAB_02_DOCS.zip"
        real = self.tmp / "elsewhere.zip"
        shutil.move(z, real); os.symlink(real, z)
        buf = io.StringIO()
        rc = E.verify_package(d, out=lambda x: buf.write(x + "\n"))
        self.check("L132", "archive replaced by a symlink to an identical file outside the package -> integrity FAIL",
                   (3, True), (rc, "symlink" in buf.getvalue()))


class T13_FilesystemSnapshotHardening(Lab):
    def test_history_requires_out_of_band_anchor(self):
        h, sha_p = promo_history(self.tmp / "anchor", "PASS", ["ACCEPT A1 {sha12}"])
        signed_append(h, "CLAUDE", "package_built", audit_id="A2", package_sha256="cd" * 32)  # a later, unrelated record
        anchor = h.records()[-1]["record_hash"]
        no_anchor = I.can_promote_baseline(h, "A1", sha_p, [])
        recs = h.records()[:-1]  # rollback: last (signed) record removed; the rest stays signed, chained and eligible
        h.path.write_text("".join(json.dumps(x, sort_keys=True) + "\n" for x in recs), encoding="utf-8")
        internal = h.verify()["status"]
        control = promote(h, "A1", sha_p, [], anchor=recs[-1]["record_hash"])   # rolled-back head as anchor: eligible
        anchored = promote(h, "A1", sha_p, [], anchor=anchor)                    # owner's stored head: rollback caught
        self.check("L146", "baseline promotion requires external history anchor; a rolled-back (still signed, chained and otherwise "
                   "eligible) history is detected only by the anchor",
                   (False, False, "PASS", True, False),
                   (no_anchor["allowed"], no_anchor["eligible"], internal, control["allowed"], anchored["allowed"]))

    def test_owner_token_requires_full_package_sha256(self):
        full, sha_full = promo_history(self.tmp / "full", "PASS", ["ACCEPT A1 {sha12}"])
        short, _ = promo_history(self.tmp / "short", "PASS", ["ACCEPT A1 " + ("ab" * 6)])
        a = I.owner_tokens(full, "A1", sha_full)["accept"]
        b = I.owner_tokens(short, "A1", sha_full)["accept"]
        self.check("L147", "owner acceptance requires all 64 SHA-256 hex characters, not a 48-bit prefix",
                   (True, False), (a, b))

    def test_external_manifest_digest(self):
        code, folder, manifest = self.export()
        good = E.verify_package(folder, out=lambda _: None, expected_manifest_sha256=manifest["manifest_sha256"])
        bad = E.verify_package(folder, out=lambda _: None, expected_manifest_sha256="0" * 64)
        malformed = E.verify_package(folder, out=lambda _: None, expected_manifest_sha256="not-a-sha256")
        self.check("L145", "out-of-band manifest digest accepts exact package and rejects wrong/malformed digest",
                   (0, 3, 3), (good, bad, malformed))


    def test_missing_digest_is_unauthenticated(self):
        code, folder, manifest = self.export()
        buf = io.StringIO()
        rc = E.verify_package(folder, out=lambda x: buf.write(x + "\n"))
        txt = buf.getvalue()
        self.check("L150", "intact clean package WITHOUT digest -> exit 5, UNAUTHENTICATED, never 'AUTHENTICATED PASS'",
                   (E.EXIT_UNAUTHENTICATED, True, False, True, False),
                   (rc, "EXTERNAL AUTHENTICITY: UNAUTHENTICATED" in txt, "AUTHENTICATED PASS" in txt.replace("NOT an authenticated PASS", ""),
                    rc not in (0, 1), "EXTERNAL AUTHENTICITY: PASS" in txt))

    def test_digest_cases(self):
        code, folder, manifest = self.export()
        q = lambda dg: E.verify_package(folder, out=lambda _: None, expected_manifest_sha256=dg)
        good = manifest["manifest_sha256"]
        msgs = []
        for bad in (good.upper(), good[:63], ""):
            buf = io.StringIO()
            E.verify_package(folder, out=lambda x: buf.write(x + "\n"), expected_manifest_sha256=bad)
            msgs.append("malformed" in buf.getvalue())
        upper = q(good.upper())            # malformed (only lowercase hex is canonical)
        short = q(good[:63])               # malformed length
        empty = q("")                      # malformed, not 'missing'
        flipped = q(good[:-1] + ("0" if good[-1] != "0" else "1"))
        summary_sha = hashlib.sha256((folder / "AUDIT_SUMMARY.md").read_bytes()).hexdigest()
        other = q(summary_sha)             # well-formed digest of another file
        self.check("L151", "digest: uppercase / 63 chars / empty / one nibble changed / digest of another file -> integrity FAIL (3)",
                   (3, 3, 3, 3, 3, [True, True, True]), (upper, short, empty, flipped, other, msgs))

    def test_tampered_package_with_old_digest(self):
        code, folder, manifest = self.export()
        good = manifest["manifest_sha256"]
        # attacker rewrites the whole package consistently: edit manifest, re-seal, rewrite sidecar via finish()
        mm = json.loads((folder / "AUDIT_MANIFEST.json").read_text())
        mm["export_date_utc"] = "2020-01-01T00:00:00+00:00"  # any consistent rewrite
        mm.pop("manifest_sha256", None)
        E.finish(folder, mm)
        unauth = E.verify_package(folder, out=lambda _: None)
        auth = E.verify_package(folder, out=lambda _: None, expected_manifest_sha256=good)
        self.check("L152", "consistently re-sealed (tampered) package: without digest only UNAUTHENTICATED (5); with the owner's digest FAIL (3)",
                   (E.EXIT_UNAUTHENTICATED, 3), (unauth, auth))

    def test_secret_file_same_size_mtime_restore_detected(self):
        root = self.tmp / "snap"; root.mkdir()
        secret = root / ".env"; secret.write_text("TOKEN=AAAA\n")
        before_stat = secret.stat()
        before = FS.fs_snapshot(root, no_read=lambda rel, name: name.startswith("."))
        secret.write_text("TOKEN=BBBB\n")
        os.utime(secret, ns=(before_stat.st_atime_ns, before_stat.st_mtime_ns))
        after = FS.fs_snapshot(root, no_read=lambda rel, name: name.startswith("."))
        diff = FS.diff_snapshots(before, after)
        self.check("L143", "same-size secret file rewrite with restored mtime is detected by ctime",
                   (True, [".env"]), (diff["changed"], diff["modified"]))

    def test_directory_metadata_change_detected(self):
        root = self.tmp / "snapdir"; root.mkdir()
        child = root / "child"; child.mkdir()
        before = FS.fs_snapshot(root)
        os.chmod(child, 0o700)
        after = FS.fs_snapshot(root)
        diff = FS.diff_snapshots(before, after)
        self.check("L144", "directory mode change is included in snapshot diff",
                   (True, ["child"]), (diff["changed"], diff["modified"]))


class T14_Ed25519ActorVerifier(Lab):
    """R1.3: cryptographic actor verification (fmae_sign). Threat model: THREAT_MODEL_ACTOR_VERIFIER.md."""
    PKG = "ab" * 32

    def _h(self, name="h.jsonl"):
        return I.History(self.tmp / name, actor_verifier=KEYRING)

    def test_rfc8032_vectors(self):
        sk1 = bytes.fromhex("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60")
        sk2 = bytes.fromhex("4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb")
        pk1, pk2 = SIG.public_key(sk1).hex(), SIG.public_key(sk2).hex()
        s1, s2 = SIG.sign(sk1, b"").hex(), SIG.sign(sk2, b"\x72").hex()
        got = (pk1 == "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a",
               s1 == "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b",
               pk2 == "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c",
               s2 == "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00",
               SIG.verify(bytes.fromhex(pk2), b"\x72", bytes.fromhex(s2)), SIG.verify(bytes.fromhex(pk2), b"\x73", bytes.fromhex(s2)))
        self.check("L153", "Ed25519 matches RFC 8032 test vectors 1 and 2 (keys, signatures); altered message rejected",
                   (True, True, True, True, True, False), got)

    def test_unsigned_and_invalid_refused(self):
        h = self._h(); out = []
        draft = h.draft("OWNER", "decision", audit_id="A1", package_sha256=self.PKG, owner_confirmation="cmsg_0123456789cd")
        good = SIG.make_proof(TEST_SEEDS["OWNER"], draft, "lab-owner")
        cases = {"no proof": None, "string proof": "trusted:OWNER",
                 "random signature": {**good, "sig": os.urandom(64).hex()},
                 "other actor's key": SIG.make_proof(TEST_SEEDS["CLAUDE"], draft, "lab-claude"),
                 "unknown key id": {**good, "key_id": "lab-nobody"},
                 "extra field": {**good, "note": "x"}}
        for name, proof in cases.items():
            try:
                h.append("OWNER", "decision", audit_id="A1", package_sha256=self.PKG, owner_confirmation="cmsg_0123456789cd",
                         at_utc=draft["at_utc"], actor_proof=proof); out.append("allowed")
            except PermissionError:
                out.append("refused")
        h.append("OWNER", "decision", audit_id="A1", package_sha256=self.PKG, owner_confirmation="cmsg_0123456789cd",
                 at_utc=draft["at_utc"], actor_proof=good); out.append("valid allowed")
        self.check("L154", "unsigned / string / random / other actor's key / unknown key / extra field -> refused; valid signature -> appended",
                   ["refused"] * 6 + ["valid allowed"], out)

    def test_altered_record_broken(self):
        h, sha_p = promo_history(self.tmp / "alt", "PASS", ["ACCEPT A1 {sha12}"])
        recs = h.records()
        recs[1]["verdict"] = "CONDITIONAL"  # alter the auditor's verdict and repair the whole hash chain
        prev = I.GENESIS
        for r in recs:
            r["prev_hash"] = prev
            r["record_hash"] = I.sha256_bytes(I.canonical_json({k: v for k, v in r.items() if k != "record_hash"}))
            prev = r["record_hash"]
        h.path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in recs), encoding="utf-8")
        v = h.verify()
        bad = [e for e in v["errors"] if "re-verification" in e]
        self.check("L155", "verdict altered, hash chain fully recomputed -> BROKEN: signature of that record fails",
                   ("BROKEN", True), (v["status"], any(e.startswith("record 2") for e in bad)))

    def test_replay_refused(self):
        h = self._h("r1.jsonl")
        rec = signed_append(h, "OWNER", "decision", audit_id="A1", package_sha256=self.PKG, owner_confirmation="cmsg_0123456789cd",
                            data={"quote": f"ACCEPT A1 {self.PKG}"})
        out = []
        try:  # same signed record appended again (position 2)
            h.append("OWNER", "decision", audit_id="A1", package_sha256=self.PKG, owner_confirmation="cmsg_0123456789cd",
                     data={"quote": f"ACCEPT A1 {self.PKG}"}, at_utc=rec["at_utc"], actor_proof=rec["actor_proof"]); out.append("allowed")
        except PermissionError:
            out.append("refused")
        h2 = self._h("r2.jsonl")
        signed_append(h2, "CLAUDE", "package_built", audit_id="A1", package_sha256=self.PKG)
        try:  # copied into another history at another position
            h2.append("OWNER", "decision", audit_id="A1", package_sha256=self.PKG, owner_confirmation="cmsg_0123456789cd",
                      data={"quote": f"ACCEPT A1 {self.PKG}"}, at_utc=rec["at_utc"], actor_proof=rec["actor_proof"]); out.append("allowed")
        except PermissionError:
            out.append("refused")
        lines = h.path.read_text().splitlines()  # duplicated line in the file itself
        h.path.write_text("\n".join(lines + lines) + "\n")
        out.append(h.verify()["status"])
        self.check("L156", "replay: signed record re-appended, copied to another history, or duplicated in the file -> refused / BROKEN",
                   ["refused", "refused", "BROKEN"], out)

    def test_package_binding(self):
        h = self._h(); out = []
        draft = h.draft("OWNER", "decision", audit_id="A1", package_sha256=self.PKG, owner_confirmation="cmsg_0123456789cd")
        proof = SIG.make_proof(TEST_SEEDS["OWNER"], draft, "lab-owner")
        for pkg in ("cd" * 32, None):
            try:
                h.append("OWNER", "decision", audit_id="A1", package_sha256=pkg, owner_confirmation="cmsg_0123456789cd",
                         at_utc=draft["at_utc"], actor_proof=proof); out.append("allowed")
            except PermissionError:
                out.append("refused")
        d2 = h.draft("OWNER", "decision", audit_id="A1", package_sha256=None, owner_confirmation="cmsg_0123456789cd")
        try:  # correctly signed, but names no package at all
            h.append("OWNER", "decision", audit_id="A1", package_sha256=None, owner_confirmation="cmsg_0123456789cd",
                     at_utc=d2["at_utc"], actor_proof=SIG.make_proof(TEST_SEEDS["OWNER"], d2, "lab-owner")); out.append("allowed")
        except PermissionError:
            out.append("refused")
        self.check("L157", "signature for package A used for package B, or for no package; correctly signed record without package -> refused",
                   ["refused", "refused", "refused"], out)

    def test_promotion_requires_crypto_and_stays_blocked(self):
        h, sha_p = promo_history(self.tmp / "pc", "PASS", ["ACCEPT A1 {sha12}"])
        anchor = h.records()[-1]["record_hash"]
        crypto = I.can_promote_baseline(h, "A1", sha_p, [], expected_history_head_hash=anchor)
        lh = I.History(self.tmp / "legacy.jsonl", actor_verifier=TRUST)
        lh.append("CLAUDE", "package_built", audit_id="A1", package_sha256=sha_p, actor_proof="trusted:CLAUDE")
        lh.append("AUDITOR", "verdict", audit_id="A1", verdict="PASS", package_sha256=sha_p, owner_confirmation="cmsg_0123456789ab",
                  actor_proof="trusted:AUDITOR")
        lh.append("OWNER", "decision", audit_id="A1", package_sha256=sha_p, owner_confirmation="cmsg_0123456789cd",
                  data={"quote": f"ACCEPT A1 {sha_p}"}, actor_proof="trusted:OWNER")
        assert lh.verify()["status"] == "PASS"  # everything but the verifier type is in order
        legacy = I.can_promote_baseline(lh, "A1", sha_p, [], expected_history_head_hash=lh.records()[-1]["record_hash"])
        self.check("L158", "all checks pass with Ed25519 keyring -> eligible, but allowed=False by policy; callable (non-crypto) verifier -> not eligible",
                   (True, False, False, False, False), (crypto["eligible"], crypto["allowed"], legacy["eligible"], legacy["allowed"],
                                                       I.BASELINE_PROMOTION_AUTHORIZED))

    def test_malleable_and_revoked(self):
        h = self._h(); out = []
        draft = h.draft("OWNER", "decision", audit_id="A1", package_sha256=self.PKG, owner_confirmation="cmsg_0123456789cd")
        proof = SIG.make_proof(TEST_SEEDS["OWNER"], draft, "lab-owner")
        sig = bytes.fromhex(proof["sig"])
        s_plus_q = (int.from_bytes(sig[32:], "little") + SIG._q).to_bytes(32, "little")
        for p in ({**proof, "sig": (sig[:32] + s_plus_q).hex()}, {**proof, "sig": proof["sig"].upper()}):
            out.append(KEYRING.verify_record(draft, p)[0])
        revoked = SIG.Ed25519Keyring([{"actor": "OWNER", "key_id": "lab-owner", "public_key": SIG.public_key(TEST_SEEDS["OWNER"]).hex(),
                                       "revoked": True}])
        out.append(revoked.verify_record(draft, proof)[0])
        out.append(KEYRING.verify_record(draft, proof)[0])
        self.check("L159", "malleable signature (s+q), uppercase hex, revoked key -> rejected; original -> accepted",
                   [False, False, False, True], out)

    def test_keyring_validation(self):
        out = []
        for keys in ([], [{"actor": "OWNER", "key_id": "key-1", "public_key": "zz" * 32}],
                     [{"actor": "ROOT", "key_id": "key-1", "public_key": SIG.public_key(b"\x01" * 32).hex()}],
                     [{"actor": "OWNER", "key_id": "key-1", "public_key": SIG.public_key(b"\x01" * 32).hex()}] * 2,
                     [{"actor": "OWNER", "key_id": "key-1", "public_key": "ff" * 32}],
                     [{"actor": "OWNER", "key_id": "k1", "public_key": SIG.public_key(b"\x01" * 32).hex()}],
                     [{"actor": "OWNER", "key_id": "key 1", "public_key": SIG.public_key(b"\x01" * 32).hex()}]):
            try:
                SIG.Ed25519Keyring(keys); out.append("accepted")
            except ValueError:
                out.append("rejected")
        f = self.tmp / "keyring.json"
        f.write_text(json.dumps({"format": "fox-delta-keyring-v1", "keys": [{"actor": "OWNER", "key_id": "key-1",
                                 "public_key": SIG.public_key(b"\x01" * 32).hex()}]}))
        out.append(type(SIG.Ed25519Keyring.load(f)).__name__)
        self.check("L160", "keyring: empty / non-hex / unknown actor / duplicate id / not a curve point / key id too short / "
                   "key id with space -> rejected; valid file loads",
                   ["rejected"] * 7 + ["Ed25519Keyring"], out)

    def test_domain_and_key_id_bound(self):
        h = self._h()
        draft = h.draft("OWNER", "decision", audit_id="A1", package_sha256=self.PKG, owner_confirmation="cmsg_0123456789cd")
        body = {k: v for k, v in draft.items() if k not in SIG.EXCLUDED}
        bare = SIG._canonical({"key_id": "lab-owner", "record": body})          # same data, no domain prefix
        no_domain = {"alg": "ed25519", "key_id": "lab-owner", "sig": SIG.sign(TEST_SEEDS["OWNER"], bare).hex()}
        pub = SIG.public_key(TEST_SEEDS["OWNER"]).hex()
        ring = SIG.Ed25519Keyring([{"actor": "OWNER", "key_id": "owner-old", "public_key": pub, "revoked": True},
                                   {"actor": "OWNER", "key_id": "owner-new", "public_key": pub}])
        old = SIG.make_proof(TEST_SEEDS["OWNER"], draft, "owner-old")          # made under the revoked key id
        moved = {**old, "key_id": "owner-new"}                                   # same key, relabelled
        self.check("L170", "signature without the FOX domain prefix -> rejected; signature made under a revoked key id and "
                   "relabelled to another id of the same key -> rejected (key id is signed)",
                   (False, False, True), (KEYRING.verify_record(draft, no_domain)[0], ring.verify_record(draft, moved)[0],
                                          ring.verify_record(draft, SIG.make_proof(TEST_SEEDS["OWNER"], draft, "owner-new"))[0]))


    def test_strict_prime_subgroup_verification(self):
        # Identity (order 1), y=0 (order 4), and y=-1 (order 2) are valid curve
        # encodings but are not acceptable Ed25519 public keys or signature R points.
        small_order = [
            b"\\x01" + b"\\x00" * 31,
            bytes(32),
            (SIG._p - 1).to_bytes(32, "little"),
        ]
        valid_public = SIG.public_key(TEST_SEEDS["OWNER"])
        got = []
        for point in small_order:
            got.append(SIG.verify(point, b"small-order A", point + b"\\x00" * 32))
            got.append(SIG.verify(valid_public, b"small-order R", point + b"\\x00" * 32))
        self.check("L171", "identity, order-4 and order-2 points rejected in both public-key and R positions",
                   [False] * 6, got)

    def test_keyring_rejects_small_order_keys(self):
        small_order = [
            b"\\x01" + b"\\x00" * 31,
            bytes(32),
            (SIG._p - 1).to_bytes(32, "little"),
        ]
        got = []
        for point in small_order:
            try:
                SIG.Ed25519Keyring([{"actor": "OWNER", "key_id": "owner-test", "public_key": point.hex()}])
                got.append("accepted")
            except ValueError:
                got.append("rejected")
        self.check("L172", "keyring rejects identity, order-4 and order-2 public keys",
                   ["rejected"] * 3, got)


class T15_ScannerCorpus(Lab):
    """R1.3: second, independent detection layer (fmae_detect) measured on the documented corpus (tests/scan_corpus.py)."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import scan_corpus
        cls.C = scan_corpus
        cls.ev = scan_corpus.evaluate()

    def _rows(self, group):
        return [r for r in self.ev["rows"] if r["group"] == group]

    def test_must_detect(self):
        missed = [r["id"] for r in self._rows("MUST_DETECT") if not r["detected"]]
        self.check("L161", f"corpus MUST_DETECT: all {len(self._rows('MUST_DETECT'))} samples found (known formats, structures, checksums, entropy)",
                   [], missed)

    def test_must_not_flag(self):
        fp = [r["id"] for r in self._rows("MUST_NOT_FLAG") if r["detected"]]
        self.check("L162", f"corpus MUST_NOT_FLAG: none of {len(self._rows('MUST_NOT_FLAG'))} harmless samples flagged (hashes, UUIDs, SRI, data URI, file names, decimals...)",
                   [], fp)

    def test_documentation_stays_true(self):
        self.check("L163", "documented KNOWN_MISSES are still missed and KNOWN_FALSE_POSITIVES still flagged (coverage report stays honest)",
                   ([], []), (self.ev["known_misses_detected"], self.ev["known_fp_not_flagged"]))

    def test_independent_layer_adds_coverage(self):
        only_indep = sorted(r["id"] for r in self._rows("MUST_DETECT") if r["detected"] and not r["regex_only"])
        self.check("L164", "samples found ONLY by the independent layer (regex layer alone misses them): OpenSSH/PGP/PuTTY keys, "
                   "unprefixed keys, Luhn cards without spaces, birth number",
                   ["D12", "D13", "D14", "D26", "D27", "D28", "D34", "D35", "D36"], only_indep)

    def test_independent_finding_blocks_export(self):
        key = self.C.rnd(40)
        (self.src / "docs" / "notes.md").write_text(f"# notes\nservice key {key}\n")
        code, d, m = self.export()
        rules = sorted({f["rule"] for f in m.get("security_findings", [])})
        self.check("L165", "entropy-only secret in a text file -> export stopped (BLOCKED_SECRET, exit 2), no ZIP written",
                   ("BLOCKED_SECRET", 2, True, False), (m["status"], code, "high_entropy_token" in rules, any(d.glob("*.zip"))))

    def test_checksum_detector_edges(self):
        D = S.D
        good_iban = "CZ65 0800 0000 1920 " + "0014 5399"  # split: the lab file itself must not trip the scanner
        got = (D._iban_ok(good_iban), D._iban_ok("CZ65 0800 0000 1920 0014 539"), D._iban_ok("CZ66 0800 0000 1920 " + "0014 5399"),
               bool(D.detect_line("rc 8501" + "32/1004")),
               D._luhn("4111111111111111"), D._luhn("4111111111111112"),
               bool(D.detect_line("rc 5301" + "01/123")), bool(D.detect_line("rc 6401" + "01/123")),
               bool(D.detect_line("rc 855212/0006")) == (int("8552120006") % 11 == 0),
               bool(D.detect_line("rc 851340/1234")))
        self.check("L166", "checksum edges: IBAN ok / wrong length / wrong check digits; birth no. with valid mod 11 but day 32; Luhn ok / bad; birth no. 3-digit before 1954 ok, after 1954 not; "
                   "mod 11 rule; impossible month",
                   (True, False, False, False, True, False, True, False, True, False), got)


class T16_RealMountFindings(Lab):
    """R1.3: found by running the lab on the real rclone FUSE mount (evidence real_mount_fs_classes.txt):
    files written seconds earlier change metadata while the snapshot hashes them -> RaceError escaped as a crash (exit 1)."""

    def _race_on_call(self, n):
        real = FS.fs_snapshot
        calls = {"n": 0}

        def fake(*a, **k):
            calls["n"] += 1
            if calls["n"] == n:
                raise FS.RaceError("docs/README.md: changed while being hashed")
            return real(*a, **k)
        return real, fake

    def test_race_in_start_snapshot(self):
        real, fake = self._race_on_call(1)
        FS.fs_snapshot = fake
        try:
            code, d, m = self.export()
        finally:
            FS.fs_snapshot = real
        self.check("L167", "source changing during the START snapshot -> controlled FAIL (exit 3), sealed manifest, no ZIP",
                   ("FAIL", 3, True, False), (m["status"], code, any("start snapshot" in e for e in m["errors"]), any(d.glob("*.zip"))))

    def test_race_in_end_snapshot(self):
        real, fake = self._race_on_call(2)
        FS.fs_snapshot = fake
        try:
            code, d, m = self.export()
        finally:
            FS.fs_snapshot = real
        buf = io.StringIO()
        vrc = E.verify_package(d, out=lambda x: buf.write(x + "\n"))
        self.check("L168", "source changing during the END snapshot -> FAIL (exit 3), originals_unchanged False; --verify says not acceptable",
                   ("FAIL", 3, False, 4), (m["status"], code, m["originals_unchanged"], vrc))

    def test_crash_never_exits_1(self):
        real = E.run
        E.run = lambda a: 1 / 0
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                code = E.main(["--project", "lab", "--config", str(self.cfg_path), "--source", str(self.src), "--out", str(self.out)])
        finally:
            E.run = real
        realv = E.verify_package
        E.verify_package = lambda *a, **k: [][1]
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                vcode = E.main(["--verify", str(self.tmp)])
        finally:
            E.verify_package = realv
        self.check("L169", "unexpected crash in export or --verify -> exit 3 (FAIL), never Python's default 1 (= PASS_WITH_WARNINGS)",
                   (3, 3), (code, vcode))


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
    md = f"# FM-AUDIT-EXPORT 1.3 TEST LAB\n\nEnvironment: {env}\n\n{summary}\n\n" + "\n".join(lines) + "\n"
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
