#!/usr/bin/env python3
"""Computes the scorecard:  python3 score.py scorecard.json [FINDINGS_REGISTER.json]"""
import json, pathlib, sys

VALUE = {"PASS": 1.0, "PARTIAL": 0.5, "FAIL": 0.0, "UNVERIFIED": 0.0}
CONFIRMED = ("CI", "API")


def compute(card):
    assert sum(c["weight"] for c in card["categories"]) == 100
    rows, total_self, total_conf = [], 0.0, 0.0
    for c in card["categories"]:
        full = sum(w for _, w, *_ in c["criteria"])
        own = 100 * sum(w * VALUE[s] for _, w, s, _, _ in c["criteria"]) / full
        conf = 100 * sum(w * VALUE[s] for _, w, s, _, k in c["criteria"] if k in CONFIRMED) / full
        total_self += own * c["weight"] / 100
        total_conf += conf * c["weight"] / 100
        rows.append((c["name"], c["weight"], own, conf))
    return rows, total_self, total_conf


def main():
    path = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "scorecard.json")
    reg = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else path.parent / "CLOSURE/FINDINGS_REGISTER.json"
    card = json.load(open(path))
    blockers = [f["id"] for f in json.load(open(reg))["findings"]
                if f["final_state"] not in ("CLOSED_VERIFIED", "NOT_APPLICABLE") and f["severity"] not in ("P2", "P3")]
    rows, own, conf = compute(card)
    print("| Category | Weight | Self-assessed /100 | Confirmed by CI or API /100 |\n|---|---|---|---|")
    for name, w, a, b in rows:
        print(f"| {name} | {w} % | {a:.0f} | {b:.0f} |")
    cap = (lambda x: min(x, 89)) if blockers else (lambda x: x)
    print(f"\nSelf-assessed score: {cap(own):.0f}/100. Confirmed score: {cap(conf):.0f}/100.")
    print(f"Open P0/P1 findings: {len(blockers)} ({', '.join(blockers)})" + (". 90+ BLOCKED" if blockers else ""))
    print("\nNot confirmed by CI or API (counted 0 in the confirmed score):")
    for c in card["categories"]:
        for n, w, s, e, k in c["criteria"]:
            if k not in CONFIRMED:
                print(f"- {n}: {s}, evidence class {k}")
    for c in card["categories"]:
        print(f"\n## {c['name']}")
        for n, w, s, e, k in c["criteria"]:
            print(f"- {s} ({w}) [{k}] {n}: {e}")


if __name__ == "__main__":
    main()
