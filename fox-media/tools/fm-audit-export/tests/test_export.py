#!/usr/bin/env python3
"""Self-tests for FM-AUDIT-EXPORT. Synthetic data only; never touches real projects.

    python3 fox-media/tools/fm-audit-export/tests/test_export.py
"""
import hashlib
import json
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
import export  # noqa: E402

HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
FAKE_GH = "ghp_" + "a" * 36  # assembled at runtime, not a real token


def png_bytes(text_chunks=()):
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0)
    idat = zlib.compress(b"\x00\x00")
    body = chunk(b"IHDR", ihdr)
    for k, v in text_chunks:
        body += chunk(b"tEXt", k.encode() + b"\x00" + v.encode())
    return b"\x89PNG\r\n\x1a\n" + body + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


def make_video(path: Path, seconds=3, comment=None, size="320x568", rate="8M"):
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=size={size}:rate=30:duration={seconds}",
           "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}",
           "-c:v", "libx264", "-b:v", rate, "-minrate", rate, "-maxrate", rate, "-bufsize", "1M",
           "-x264-params", "nal-hrd=cbr", "-c:a", "aac", "-shortest"]
    if comment:
        cmd += ["-metadata", f"comment={comment}"]
    subprocess.run(cmd + [str(path)], check=True)


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="fmae_test_"))
        self.src = self.tmp / "PKG"
        self.out = self.tmp / "out"
        (self.src / "package").mkdir(parents=True)
        (self.src / "docs").mkdir()
        (self.src / "tests").mkdir()
        (self.src / "package" / "main.py").write_text("x = 1\nkey = os.environ.get('API_KEY')\n")
        (self.src / "docs" / "README.md").write_text("# Demo\n")
        (self.src / "docs" / "sheet.png").write_bytes(png_bytes([("Software", "demo")]))
        (self.src / "tests" / "qc.json").write_text('{"ok": true}\n')
        (self.src / "package" / "__pycache__").mkdir()
        (self.src / "package" / "__pycache__" / "main.cpython-313.pyc").write_bytes(b"\x00cache")
        cfg = json.loads((TOOL_DIR / "config.json").read_text())
        cfg["projects"] = {"demo": {"name": "DEMO", "prefix": "DEMO", "package_version": "0.0", "source": ".",
                                    "archives": [{"id": "01_CODE", "title": "code", "include": ["package/**/*"]},
                                                 {"id": "02_DOCS", "title": "docs", "include": ["docs/**/*", "*.md"]},
                                                 {"id": "03_TESTS", "title": "tests", "include": ["tests/**/*", "**/*"]}]}}
        self.cfg_path = self.tmp / "config.json"
        self.cfg = cfg
        self.save_cfg()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def save_cfg(self):
        self.cfg_path.write_text(json.dumps(self.cfg))

    def snapshot(self):
        return {p.relative_to(self.src).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in self.src.rglob("*") if p.is_file()}

    def run_export(self, *extra):
        before = self.snapshot()
        code = export.main(["--project", "demo", "--config", str(self.cfg_path), "--source", str(self.src),
                            "--out", str(self.out), *extra])
        self.assertEqual(before, self.snapshot(), "source files must not change")
        d = sorted(self.out.iterdir())[-1]
        return code, d, json.loads((d / "AUDIT_MANIFEST.json").read_text())

    # --- baseline
    def test_clean_package_passes(self):
        code, d, m = self.run_export()
        self.assertIn(m["status"], ("PASS", "PASS_WITH_WARNINGS"))
        self.assertTrue(m["originals_unchanged"])
        self.assertTrue(all(a["verification"]["status"] == "PASS" for a in m["archives"]))
        self.assertTrue(any("__pycache__" in e["path"] for e in m["excluded"]))

    # --- split_bytes (T1-T4)
    def _big_file(self):
        (self.src / "tests" / "big.bin.mp4").write_bytes(bytes(range(256)) * 4096)  # 1 MB, fake mp4 name

    @unittest.skipUnless(HAS_FFMPEG, "ffprobe needed for media classification")
    def test_split_bytes_manifest_and_reassembly(self):
        make_video(self.src / "tests" / "big.mp4", seconds=2)
        size = (self.src / "tests" / "big.mp4").stat().st_size
        self.cfg["split_chunk_mb"] = 0.1
        self.save_cfg()
        code, d, m = self.run_export("--max-mb", str(round(size / 1048576 * 0.6, 3)), "--oversize", "split_bytes")
        sp = [a for a in m["archives"] if a["delivery"] == "split"]
        self.assertEqual(len(sp), 1)
        a = sp[0]
        self.assertFalse((d / a["archive"]).exists(), "T1: source ZIP must be absent after split")
        self.assertFalse(a["present_in_output"])
        for p in a["parts"]:
            self.assertTrue((d / p["file"]).exists(), "T1: every part present")
        self.assertEqual(sum(p["size"] for p in a["parts"]), a["source_archive"]["size"], "T2: sizes add up")
        h = hashlib.sha256(b"".join((d / p["file"]).read_bytes() for p in a["parts"])).hexdigest()
        self.assertEqual(h, a["source_archive"]["sha256"], "T2: joined SHA-256 equals source archive")
        self.assertEqual(a["reassembly_check"]["status"], "PASS", "T3")
        self.assertTrue((d / a["join_file"]).exists())
        self.assertFalse(list(d.glob("*.reassembly-check")), "temp file removed")

    def test_split_verify_detects_corruption(self):
        """T4: corrupted part -> reassembly FAIL."""
        self._big_file()
        files = [{"path": "tests/big.bin.mp4", "size": 1048576,
                  "sha256": hashlib.sha256((self.src / "tests/big.bin.mp4").read_bytes()).hexdigest()}]
        self.out.mkdir()
        zp = self.out / "X.zip"
        export.write_zip(zp, files, lambda f: self.src / f["path"], self.cfg)
        rec = {"size": zp.stat().st_size, "sha256": export.sha256_file(zp)}
        orig_split = export.Path.write_bytes

        calls = {"n": 0}

        def corrupt(self_path, data):
            calls["n"] += 1
            if calls["n"] == 2:  # second part written with one flipped byte
                data = bytes([data[0] ^ 0xFF]) + data[1:]
            return orig_split(self_path, data)
        export.Path.write_bytes = corrupt
        try:
            res = export.split_and_verify(zp, files, 0.3, rec)
        finally:
            export.Path.write_bytes = orig_split
        self.assertEqual(res["reassembly_check"]["status"], "FAIL")

    # --- security classes (T5-T9)
    def test_unknown_binary_excluded_by_default(self):
        (self.src / "tests" / "blob.dat").write_bytes(b"\x00\x01\x02binary")
        code, d, m = self.run_export()
        ex = [e for e in m["excluded"] if e["path"] == "tests/blob.dat"]
        self.assertTrue(ex and "UNVERIFIED" in ex[0]["reason"], "T5")
        self.assertNotIn("tests/blob.dat", [f["path"] for f in m["files"]])
        self.assertEqual(m["status"], "PASS_WITH_WARNINGS")

    def test_unknown_binary_include_with_warning(self):
        (self.src / "tests" / "blob.dat").write_bytes(b"\x00\x01\x02binary")
        code, d, m = self.run_export("--unknown", "include_with_warning")
        f = [x for x in m["files"] if x["path"] == "tests/blob.dat"][0]
        self.assertEqual((f["scan_class"], f["status"]), ("UNVERIFIED", "included"))
        self.assertEqual(m["status"], "PASS_WITH_WARNINGS")

    def test_nested_archive_unverified(self):
        with zipfile.ZipFile(self.src / "tests" / "inner.zip", "w") as z:
            z.writestr("a.txt", "x")
        code, d, m = self.run_export()
        self.assertTrue(any(e["path"] == "tests/inner.zip" and "nested archive" in e["reason"] for e in m["excluded"]))

    def test_extensionless_text_with_token_stops(self):
        (self.src / "package" / "NOTES").write_text(f"token here {FAKE_GH}\n")
        code, d, m = self.run_export()
        self.assertEqual((code, m["status"]), (2, "BLOCKED_SECRET"), "T6")
        self.assertFalse(list(d.glob("*.zip")), "no archives on block")
        self.assertNotIn(FAKE_GH, (d / "AUDIT_MANIFEST.json").read_text(), "value must be masked")

    def test_png_text_chunk_email_stops(self):
        (self.src / "docs" / "leak.png").write_bytes(png_bytes([("Author", "test.person" + "@" + "mail.invalid")]))
        code, d, m = self.run_export()
        self.assertEqual(code, 2, "T7")
        self.assertTrue(any(f["path"] == "docs/leak.png" and f["rule"] == "email_address" for f in m["security_findings"]))

    @unittest.skipUnless(HAS_FFMPEG, "ffmpeg needed")
    def test_mp4_comment_tag_token_stops(self):
        make_video(self.src / "tests" / "clip.mp4", seconds=1, comment=f"key {FAKE_GH}", rate="500k")
        code, d, m = self.run_export()
        self.assertEqual(code, 2, "T8")
        self.assertTrue(any(f["path"] == "tests/clip.mp4" and f["rule"] == "github_token" for f in m["security_findings"]))

    def test_unchecked_media_included_with_warning(self):
        (self.src / "docs" / "photo.heic").write_bytes(b"\x00\x00\x00\x18ftypheic fake")
        code, d, m = self.run_export()
        f = [x for x in m["files"] if x["path"] == "docs/photo.heic"][0]
        self.assertEqual((f["scan_class"], f["verification"], f["status"]), ("MEDIA_META_UNCHECKED", "NONE", "included"), "T9")
        self.assertEqual(m["status"], "PASS_WITH_WARNINGS")
        self.assertFalse(m["complete_verification"])
        self.assertTrue(any("photo.heic" in w and "metadata not verified" in w.lower() for w in m["warnings"]))

    def test_secret_named_file_not_read(self):
        (self.src / ".env").write_text(f"T={FAKE_GH}\n")
        code, d, m = self.run_export()
        self.assertNotEqual(code, 2, ".env is excluded by name, never scanned or packed")
        e = [x for x in m["excluded"] if x["path"] == ".env"][0]
        self.assertIsNone(e["sha256"])

    # --- oversize video policy
    @unittest.skipUnless(HAS_FFMPEG, "ffmpeg needed")
    def test_withhold_review_copy(self):
        make_video(self.src / "tests" / "demo.mp4", seconds=3, size="540x960", rate="6M")
        orig = self.src / "tests" / "demo.mp4"
        size = orig.stat().st_size
        limit_mb = round(size / 1048576 * 0.5, 3)
        code, d, m = self.run_export("--max-mb", str(limit_mb))
        self.assertEqual(m["withheld"][0]["path"], "tests/demo.mp4")
        self.assertEqual(m["withheld"][0]["sha256"], hashlib.sha256(orig.read_bytes()).hexdigest())
        st = [f for f in m["files"] if f["path"] == "tests/demo.mp4"][0]["status"]
        self.assertEqual(st, "withheld_oversize")
        rc = m["derived_files"][0]
        self.assertIn("NOT ORIGINAL", rc["label"])
        arc = [a for a in m["archives"] if a["kind"] == "review"][0]
        self.assertLessEqual(arc["size"], limit_mb * 1048576)
        self.assertEqual(arc["verification"]["status"], "PASS")
        with zipfile.ZipFile(d / arc["archive"]) as z:
            self.assertEqual(z.namelist(), ["tests/demo_REVIEW-COPY.mp4"])
        self.assertFalse((d / ".work").exists())
        for a in m["archives"]:
            if a["kind"] != "review":
                with zipfile.ZipFile(d / a["archive"]) as z:
                    self.assertNotIn("tests/demo.mp4", z.namelist())


    def test_verify_split_package_reassembles_archive(self):
        self._big_file()
        source_file = self.src / "tests" / "big.bin.mp4"
        members = [{"path": "tests/big.bin.mp4", "size": source_file.stat().st_size,
                    "sha256": hashlib.sha256(source_file.read_bytes()).hexdigest()}]
        self.out.mkdir()
        zp = self.out / "SPLIT.zip"
        export.write_zip(zp, members, lambda f: self.src / f["path"], self.cfg)
        source_archive = {"size": zp.stat().st_size, "sha256": export.sha256_file(zp)}
        split = export.split_and_verify(zp, members, 0.3, source_archive)
        manifest = {"archives": [{"archive": "SPLIT.zip", "delivery": "split", "members": members,
                                  "source_archive": source_archive, **split}]}
        export.I.seal_manifest(manifest)
        (self.out / "AUDIT_MANIFEST.json").write_text(json.dumps(manifest), encoding="utf-8")
        (self.out / "AUDIT_MANIFEST.sha256").write_text(manifest["manifest_sha256"] + "  test\\n", encoding="ascii")
        self.assertEqual(export.verify_package(self.out), 0)
        first_part = self.out / split["parts"][0]["file"]
        corrupted = bytearray(first_part.read_bytes())
        corrupted[0] ^= 0x01
        first_part.write_bytes(corrupted)
        self.assertEqual(export.verify_package(self.out), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
