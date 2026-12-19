# FM-AUDIT-EXPORT changelog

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
