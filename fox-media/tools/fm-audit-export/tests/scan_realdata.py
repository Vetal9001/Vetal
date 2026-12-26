"""Read-only false-positive measurement of the scanner on real folders (prints counts only, never content).

    python3 tests/scan_realdata.py FOLDER [FOLDER ...]

Walks every regular UTF-8 text file (<= 20 MB, symlinks skipped, .git skipped), runs both layers of the
scanner line by line and prints: files, lines, findings per layer and rule. Nothing is written or changed.
"""
import collections
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fmae_scan as S  # noqa: E402

files = lines = 0
cnt = collections.Counter()
for root in sys.argv[1:]:
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in (".git", "__pycache__", "node_modules")]
        for f in fn:
            p = os.path.join(dp, f)
            if os.path.islink(p) or os.path.getsize(p) > 20_000_000:
                continue
            try:
                text = open(p, "rb").read().decode("utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            files += 1
            ls = text.splitlines()
            lines += len(ls)
            for x in S.scan_lines(ls, "x", []):
                cnt[(x["layer"], x["rule"])] += 1
print(f"text files: {files}, lines: {lines}")
for (layer, rule), n in sorted(cnt.items()):
    print(f"{layer:12s} {rule:28s} {n}")
print("independent-layer findings total:", sum(n for (l, _), n in cnt.items() if l == "independent"))
