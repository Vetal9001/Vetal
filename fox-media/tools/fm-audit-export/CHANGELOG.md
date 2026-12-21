# FM-AUDIT-EXPORT changelog

## 1.2.0 — 2026-12-21 (FM-DELTA-001-R1.1, quality upgrade)
- Integrity: Git snapshot (commit, branch, tracked/untracked/ignored/modified in scope) before and after; staging copy of every file with stat check (TOCTOU guard), all scanning and packing from the copy; originals re-hashed at the end.
- Canonical sealed manifest (`manifest_format: 2`, `manifest_sha256`, `AUDIT_MANIFEST.sha256`), `members` per archive, `--verify FOLDER`.
- ZIP verification: duplicate members, unsafe names, missing/extra members, read errors.
- New module `fmae_scan.py`: strict decoding (no `errors="replace"` in security paths), rewritten PNG parser (CRC, bounds, IHDR first, trailing data, bounded inflate), JPEG/WEBP/EXIF/GPS parsers, OOXML (XLSX/DOCX/PPTX) scan incl. macros, bombs, author metadata. Malformed file → `UNVERIFIED`, never included by default.
- Verification level FULL/NONE per file; `complete_verification`; PASS only when all FULL; `--strict` → `INCOMPLETE` (exit 4). Safe behaviour without ffprobe/ffmpeg.
- New module `fmae_integrity.py` (FOX DELTA prototype, not authorized for operational use): paste parts ≤12,000 chars with package/part hashes, STALE / stale-evidence checks, hash-chained audit history with CLAUDE/AUDITOR/OWNER roles, DEEP completeness and baseline gates.
- `tests/test_lab.py`: 67 scenarios with expected/actual table.

### Migration notes 1.1 → 1.2
- Manifest consumers: `manifest_format` 2; new fields `git`, `verification_counts`, `complete_verification`, `errors`, `manifest_sha256`, `archives[].members`, `files[].verification`. Do not edit the manifest by hand: the seal breaks (`--verify` → FAIL).
- New exit code 4 (`INCOMPLETE`, only with `--strict`).
- `.jpg/.jpeg/.webp/.xlsx/.docx/.pptx` are now parsed: a broken or macro-bearing file that 1.1 included with a warning is now `UNVERIFIED` and excluded.
- Text with invalid UTF-8 that 1.1 scanned with replacement characters is now `UNVERIFIED` and excluded (still scanned for secrets byte-wise).
- New config keys under `scan`: `limits`, `ooxml_extensions`, `meta_unchecked_extensions`. Old configs work: missing keys fall back to built-in defaults.
- When run from a copy of the tool outside the FOX MEDIA folder, pass `--base`.

## 1.1.0 — 2026-12-19 (fixes after independent audit of 1.0)
- split_bytes: manifest records the split source ZIP as `present_in_output: false` with its size/SHA-256, every part (index, size, SHA-256), and a reassembly check (size, SHA-256, CRC, member hashes); `*.JOIN.txt` with join command.
- Scan classes per file: TEXT_SCANNED, TEXT_SNIFFED, MEDIA_META_CHECKED, MEDIA_META_UNCHECKED, UNVERIFIED. Unknown binaries and nested archives excluded by default (`scan.unknown_policy`), allowlist only by path + SHA-256.
- Metadata scan: PNG text chunks (stdlib), video/audio container and stream tags (ffprobe).
- Text scan streamed line by line, no size cap (1.0 blocked text files > 20 MB).
- Oversize policy default `withhold_review_copy`: original withheld with SHA-256 + media info, new labelled review copy under the limit; also `withhold`, `own_archive`, `split_bytes`.
- base_dir no longer hard-coded; repo example manifest is synthetic; `.gitignore` for exports.
- Self-tests `tests/test_export.py` (12 tests, synthetic data).

## 1.0.0 — 2026-12-18
- First version.
