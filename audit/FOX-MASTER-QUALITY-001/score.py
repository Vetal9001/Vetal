#!/usr/bin/env python3
"""Computes FOX-COMPANY-SCORECARD from scorecard.json:  python3 score.py scorecard.json"""
import json, sys
d = json.load(open(sys.argv[1] if len(sys.argv) > 1 else "scorecard.json"))
V = {"PASS": 1.0, "PARTIAL": 0.5, "FAIL": 0.0, "UNVERIFIED": 0.0}
assert sum(c["weight"] for c in d["categories"]) == 100
total, lines = 0.0, ["| Category | Weight | Score /100 | Points |", "|---|---|---|---|"]
for c in d["categories"]:
    full = sum(w for _, w, _, _ in c["criteria"])
    got = sum(w * V[s] for _, w, s, _ in c["criteria"])
    score = 100 * got / full
    total += score * c["weight"] / 100
    lines.append(f"| {c['name']} | {c['weight']} % | {score:.0f} | {score * c['weight'] / 100:.1f} |")
blockers = [b for b in d["open_blockers"] if b[1] in ("P0", "P1")]
rating = min(total, 89) if blockers else total
lines += ["", f"Weighted score: {total:.0f}/100. Open P0/P1 blockers: {len(blockers)}. Rating: {rating:.0f}/100" + (" (90+ BLOCKED)" if blockers else "")]
print("\n".join(lines))
for c in d["categories"]:
    print(f"\n## {c['name']}")
    for name, w, s, ev in c["criteria"]:
        print(f"- {s:10} ({w}) {name} — {ev}")
