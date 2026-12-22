# FM-AUDIT-EXPORT changelog

## 1.3.0 — 2026-12-22 (FM-DELTA-001-R1.2, independent audit remediation)
- Non-Git filesystem snapshot (`fmae_fs.py`) of every entry before and after export; diff reports additions, deletions, modifications, renames, type changes, incl. excluded/ignored and secret-named (stat only) entries. Any change -> FAIL.
- Symlink-race safe access: all reads through directory fds with O_NOFOLLOW; staged hash must equal the snapshot hash. FUSE (rclone) detected: synthetic inode numbers not used as identity.
- `--verify` rewritten: sidecar required (seal + summary hash), status/consistency checks, split parts reassembled and verified, unmanifested files detected, integrity reported separately from acceptance (exit 0/1/3/4).
- FULL only when every metadata section is inspected: new parsers for C2PA/JUMBF, CBOR, ICC, ISO-BMFF (MP4/MOV/M4A), WAV; EXIF strict (all ASCII tags, XP*/UserComment UTF-16, IFD1 thumbnail, XMP, ICC); new class `MEDIA_META_PARTIAL` (NONE). zlib unused data -> UNVERIFIED.
- `fmae_integrity`: verify_parts index/count checks; evidence freshness (real output, output hash, complete input coverage, timestamps) returns an overall status; DEEP completeness recomputes real hashes from a checkout; baseline promotion needs owner tokens bound to the package hash; ACCEPTED_RISK needs a WAIVER token; P0 never waivable.
- Tests: test_lab 125 scenarios (69 -> 125), test_export 12. Mutation check: 41 mutants.

### Migration notes 1.2 -> 1.3
- Manifest `manifest_format` 3: new `fs_snapshot` (start entries, end summary, diff), `archives[].join_sha256` for split. `--verify` accepts only format 3.
- `AUDIT_MANIFEST.sha256` now has two lines (manifest seal, AUDIT_SUMMARY.md hash) and is mandatory.
- `--verify` exit codes changed: 1 = PASS_WITH_WARNINGS package, 4 = intact but not acceptable package.
- Files that 1.2 reported as `MEDIA_META_CHECKED`/FULL can now be `MEDIA_META_PARTIAL`/NONE (e.g. JPEG with MakerNote, MKV). MP4 no longer needs ffprobe for FULL.
- Fake/placeholder JPEGs, PNGs with unknown private chunks or zlib trailing data change class (UNVERIFIED / PARTIAL).
- `fmae_integrity` API: `check_evidence_fresh` returns a dict; `check_deep_complete(package, root)`; `can_promote_baseline(history, audit_id, package_sha256, findings)`; `required_mode(..., accepted_risks=...)`.
- New config limits (defaults built in): `scan.limits.icc_max_bytes`, `scan.limits.bmff_max_box_bytes`. POSIX only.

## 1.2.0 — 2026-12-21 (FM-DELTA-001-R1.1, quality upgrade)
- Integrity: Git snapshot (commit, branch, tracked/untracked/ignored/modified in scope) before and after; staging copy of every file with stat check (TOCTOU guard), all scanning and packing from the copy; originals re-hashed at the end.
- Canonical sealed manifest (`manifest_format: 2`, `manifest_sha256`, `AUDIT_MANIFEST.sha256`), `members` per archive, `--verify FOLDER`.
- ZIP verification: duplicate members, unsafe names, missing/extra members, read errors.
- New module `fmae_scan.py`: strict decoding (no `errors="replace"` in security paths), rewritten PNG parser (CRC, bounds, IHDR first, trailing data, bounded inflate), JPEG/WEBP/EXIF/GPS parsers, OOXML (XLSX/DOCX/PPTX) scan incl. macros, bombs, author metadata. Malformed file → `UNVERIFIED`, never included by default.
- Verification level FULL/NONE per file; `complete_verification`; PASS only when all FULL; `--strict` → `INCOMPLETE` (exit 4). Safe behaviour without ffprobe/ffmpeg.
- New module `fmae_integrity.py` (FOX DELTA prototype, not authorized for operational use): paste parts ≤12,000 chars with package/part hashes, STALE / stale-evidence checks, hash-chained audit history with CLAUDE/AUDITOR/OWNER roles, DEEP completeness and baseline gates.
- `tests/test_lab.py`: 69 scenarios with expected/actual table (67 at first commit d5a6c23, 69 at ddb799d).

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
