# FM-AUDIT-EXPORT changelog

## 1.3.0-R1.3.1 — 2026-12-23 (strict Ed25519 point validation; pending independent review)
- Fixed a critical Ed25519 verification flaw: curve decoding alone admitted small-order points, including the identity. An attacker could use identity A, identity R and S=0 to satisfy the verification equation without an authentic signature.
- Verification now requires canonical, non-identity points in the prime-order subgroup for both public key A and signature point R; keyring loading enforces the same rule.
- Added L171–L172 for identity, order-2 and order-4 points in both signature positions and keyring public keys. RFC vectors remain required to pass.
- This patch does not anchor the keyring or provision owner/auditor keys; F-R13-02 and F-R13-03 remain OPEN. Not accepted until CI and independent review pass.

## 1.3.0-R1.3 — 2026-12-23 (FM-DELTA-001-R1.3.0; submitted for independent review, not accepted)
- `--verify` without `--expected-manifest-sha256` exits 5 (`INTACT BUT UNAUTHENTICATED`), never 0/1; 0/1 only after the out-of-band manifest digest matched. Malformed, missing and tampered digests tested (L150–L152, test_export).
- `fmae_sign.py`: pure-Python Ed25519 (RFC 8032 vectors 1–2) and `Ed25519Keyring` (public keys per actor, revocation, strict s < q, lowercase hex). History records are signed over the canonical record body (incl. `prev_hash`, index, `package_sha256`), checked on append and on every verify; unsigned, foreign-key, altered, replayed and revoked records are rejected (L153–L160). Threat model: `THREAT_MODEL_ACTOR_VERIFIER.md`. Promotion requires the cryptographic keyring and is still hard-blocked by `BASELINE_PROMOTION_AUTHORIZED = False`.
- Scanner: second, independent layer `fmae_detect.py` (entropy, Luhn + issuer, IBAN mod 97, CZ/SK birth number, JWT header, OpenSSH/PuTTY/PGP structure) and 8 more regex rules; documented corpus `tests/scan_corpus.py` (37 detect, 21 harmless, 7 known misses, 2 known false positives), real-data measurement `tests/scan_realdata.py`, report `SCANNER_COVERAGE.md` (L161–L166).
- Bug found by running the lab on the real rclone mount: a file changing during the start or end snapshot raised an uncaught `RaceError` (exit 1 = PASS_WITH_WARNINGS). Now a sealed FAIL manifest (exit 3); any unexpected crash of export or `--verify` exits 3 (L167–L169).
- Mutation testing found weak tests and one detector gap, fixed: L146 and L158 now check eligibility (allowed is always False by policy), L150 checks the exact label, L151 the malformed-digest message, L160 bad key ids, L166 IBAN check digits and impossible dates, new L170 (domain prefix and key id are signed); the hex filter of the entropy detector no longer skips mixed-case tokens.
- `tool_version` in new manifests is `1.3.0-R1.3` (R1.2, R1.2.1 and R1.3 all wrote `1.3.0` before).
- L146 rewritten after mutation testing showed it no longer isolated the anchor: the rolled-back history is now otherwise eligible.
- Tests: test_lab 170 checks (GitHub CI: 169, L125 skipped there; real-mount runs kept in the audit package), test_export 13.

## 1.3.0-R1.2.1 — 2026-12-22 (post-audit security hardening; pending final independent verification)
- Filesystem snapshots now include ctime_ns and compare directory, symlink, file and root metadata; same-size secret-file rewrites with restored mtime are covered by a regression test.
- DEEP now requires an exact clean Git checkout at new_commit, base_commit, non-empty canonical scope, symlink-free path traversal, complete file coverage, exact Git diff and exact name-status change records.
- Added adversarial tests for traversal, symlink escape, stale checkout HEAD, forged diff, empty/non-canonical scope, secret-file ctime changes and directory metadata changes.
- `--verify --expected-manifest-sha256 <64-hex>` checks the manifest digest against an out-of-band value. Without it, the tool explicitly reports that external authenticity was not checked.
- Baseline promotion requires an out-of-band history head anchor; owner ACCEPT / ACCEPT-CONDITIONAL / WAIVER tokens now bind to the full 64-character package SHA-256.
- Config: NOCT `proto/` (11 files) added to the audit scope as archive `04_PROTO` by owner decision 22.12 (closes the scope question of F-R11-08).
- Test L148: the staged content-hash check stays tested with FUSE-like ctime (= mtime, as on the real rclone mount; verified on the mount 22.12).
- Latest verified CI: 147 Lab checks PASS; unittest ran 148 tests with 1 skipped (L125: real project-files mount unavailable in GitHub CI); exporter tests 13/13 PASS. L125 remains a separately required environment check.

## 1.3.0 — 2026-12-22 (FM-DELTA-001-R1.2, independent audit remediation)
- Non-Git filesystem snapshot (`fmae_fs.py`) of every entry before and after export; diff reports additions, deletions, modifications, renames, type changes, incl. excluded/ignored and secret-named (stat only) entries. Any change -> FAIL.
- Symlink-race safe access: all reads through directory fds with O_NOFOLLOW; staged hash must equal the snapshot hash. FUSE (rclone) detected: synthetic inode numbers not used as identity.
- `--verify` rewritten: sidecar required (seal + summary hash), status/consistency checks, split parts reassembled and verified, unmanifested files detected, integrity reported separately from acceptance (exit 0/1/3/4).
- FULL only when every metadata section is inspected: new parsers for C2PA/JUMBF, CBOR, ICC, ISO-BMFF (MP4/MOV/M4A), WAV; EXIF strict (all ASCII tags, XP*/UserComment UTF-16, IFD1 thumbnail, XMP, ICC); new class `MEDIA_META_PARTIAL` (NONE). zlib unused data -> UNVERIFIED.
- `fmae_integrity`: verify_parts index/count checks; evidence freshness (real output, output hash, complete input coverage, timestamps) returns an overall status; DEEP completeness recomputes real hashes from a checkout; baseline promotion needs owner tokens bound to the package hash; ACCEPTED_RISK needs a WAIVER token; P0 never waivable.
- Merged the owner's commit 5518428 (1.2.1, below): its PNG/JPEG/WEBP checks, path-safe and fail-closed `--verify`, trusted `actor_verifier` for the history and its tests are kept, and so are its follow-up commits up to a4ae7cb (evidence hash-format checks, non-canonical history JSON, CI workflow); its test_lab checks were renumbered (L70->L126, L71->L128, L72->L129, L73->L133, L74->L130, L75->L135, L76->L136) and adapted to the 1.3 APIs; its test_export split test now builds a real format-3 package.
- Tests: test_lab 136 checks (69 at 1.2.0), test_export 13. Mutation check: 49 mutants (48 killed, G28 equivalent).

### Migration notes 1.2 -> 1.3
- Manifest `manifest_format` 3: new `fs_snapshot` (start entries, end summary, diff), `archives[].join_sha256` for split. `--verify` accepts only format 3.
- `AUDIT_MANIFEST.sha256` now has two lines (manifest seal, AUDIT_SUMMARY.md hash) and is mandatory.
- `--verify` exit codes changed: 1 = PASS_WITH_WARNINGS package, 4 = intact but not acceptable package.
- Files that 1.2 reported as `MEDIA_META_CHECKED`/FULL can now be `MEDIA_META_PARTIAL`/NONE (e.g. JPEG with MakerNote, MKV). MP4 no longer needs ffprobe for FULL.
- Fake/placeholder JPEGs, PNGs with unknown private chunks or zlib trailing data change class (UNVERIFIED / PARTIAL).
- `fmae_integrity` API: `check_evidence_fresh` returns a dict; `check_deep_complete(package, root)` (1.2.1 `test_output` field replaced by the `evidence` list); `can_promote_baseline(history, audit_id, package_sha256, findings)` — owner proof comes from the history's trusted `actor_verifier` (1.2.1 `owner_verifier` argument folded into it); `required_mode(..., accepted_risks=...)`.
- New config limits (defaults built in): `scan.limits.icc_max_bytes`, `scan.limits.bmff_max_box_bytes`. POSIX only.

## 1.2.1 — 2026-12-22 (hardening after independent audit)
- PNG: enforce a first-position 13-byte IHDR, zero-length IEND, non-empty IDAT, and reject trailing bytes after IEND.
- Compressed PNG metadata: reject unused/trailing bytes after the zlib stream, in addition to decompression bounds and EOF checks.
- JPEG: EOI before SOS is malformed; EOI must be the exact final two bytes. Early-EOI files become UNVERIFIED.
- EXIF: remove lossy `errors="ignore"` decoding; malformed UTF-16/UserComment data fails closed.
- WEBP: validate chunk padding bounds and reject non-zero padding.
- Git snapshot comparison now includes ignored paths.
- Evidence freshness requires complete input-hash coverage and valid 40/64-character commit IDs plus 64-character SHA-256 input hashes by default (or explicit `required_evidence_inputs`).
- DEEP gate validates SHA-256 syntax and checks critical full-source text against its checksum; placeholders no longer satisfy completeness.
- History append and verification require a trusted external `actor_verifier` to authenticate actor proofs; caller-supplied role strings and confirmation references are not authentication. Malformed/non-canonical history records fail closed rather than crashing.
- Baseline promotion requires an external owner-proof verifier.
- `--verify` requires the manifest sidecar, validates manifest/member/path structures, rejects path traversal and symlink escapes, and reconstructs split archives to verify joined size/hash, ZIP CRC and member hashes.
- ZIP duplicate-member detection is linear-time (`Counter`).
- Added adversarial tests for actor spoofing, missing/invalid evidence hashes, malformed history JSON, JPEG early EOI, trailing zlib data, malformed PNG IHDR, and split-package reassembly/corruption.
- Operational FOX DELTA remains disabled; no baseline promotion or deployment is authorized.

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
