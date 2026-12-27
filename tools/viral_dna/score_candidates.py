#!/usr/bin/env python3
"""Rank public video candidates for FOX MEDIA VIRAL DNA.

Input: JSON array of candidate records. Output: ranked JSON report.
No network access, scraping, credentials, or external dependencies.
The collector/source adapters are deliberately separate from this deterministic
scoring core so that source failures and missing evidence remain visible.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def absolute_scale_points(views: int) -> float:
    """0..25 points; logarithmic between public-view discovery bands."""
    if views <= 0:
        return 0.0
    if views < 1_000_000:
        return round(10.0 * math.log10(max(1, views) / 10_000) / 2.0, 2) if views > 10_000 else 0.0
    if views < 10_000_000:
        return round(10.0 + 8.0 * math.log10(views / 1_000_000), 2)
    if views < 50_000_000:
        return round(18.0 + 7.0 * math.log10(views / 10_000_000) / math.log10(5), 2)
    return 25.0


def outlier_points(ratio: float | None) -> float:
    if ratio is None or ratio <= 1:
        return 0.0
    # 3x=7, 5x=12, 10x=20, 25x+=25.
    anchors = [(1.0, 0.0), (3.0, 7.0), (5.0, 12.0), (10.0, 20.0), (25.0, 25.0)]
    for (x0, y0), (x1, y1) in zip(anchors, anchors[1:]):
        if ratio <= x1:
            t = (math.log(ratio) - math.log(x0)) / (math.log(x1) - math.log(x0))
            return round(y0 + t * (y1 - y0), 2)
    return 25.0


def momentum_points(current: int, previous_24h: int | None, previous_7d: int | None) -> tuple[float, bool]:
    """0..20; only use dated snapshots, never infer velocity from lifetime views."""
    if previous_24h is None or previous_24h < 0 or current < previous_24h:
        return 0.0, False
    daily_gain = current - previous_24h
    # Use log scaling; 100k/day reaches the cap. A 7d snapshot strengthens confidence,
    # but is not required for a valid 24h delta.
    points = 20.0 * math.log1p(daily_gain) / math.log1p(100_000)
    if previous_7d is not None and previous_7d >= 0 and current >= previous_7d:
        weekly_daily = (current - previous_7d) / 7.0
        if weekly_daily > daily_gain:
            points = min(20.0, points * 0.75 + 5.0)
    return round(clamp(points, 0.0, 20.0), 2), True


def replication_points(independent_channels: int, languages: int) -> float:
    channel_score = min(max(independent_channels, 0), 5) / 5.0 * 14.0
    language_score = min(max(languages, 0), 3) / 3.0 * 6.0
    return round(channel_score + language_score, 2)


def score_candidate(item: dict[str, Any]) -> dict[str, Any]:
    views = max(0, int(item.get("views") or 0))
    ratio_raw = item.get("outlier_ratio")
    ratio = float(ratio_raw) if ratio_raw is not None else None
    scale = absolute_scale_points(views)
    outlier = outlier_points(ratio)
    momentum, has_momentum = momentum_points(
        views,
        item.get("views_24h_ago"),
        item.get("views_7d_ago"),
    )
    independent_channels = int(item.get("independent_channels") or 0)
    languages = int(item.get("languages") or 0)
    replication = replication_points(independent_channels, languages)
    transferability = clamp(float(item.get("transferability_0_10") or 0), 0, 10) * 1.0

    total = round(scale + outlier + momentum + replication + transferability, 2)
    baseline_n = int(item.get("baseline_sample_size") or 0)
    video_inspected = bool(item.get("video_inspected"))
    source_verified = bool(item.get("source_verified"))
    confidence_signals = sum([
        source_verified,
        baseline_n >= 8,
        has_momentum,
        independent_channels >= 3,
        video_inspected,
    ])
    confidence = "HIGH" if confidence_signals >= 4 else "MEDIUM" if confidence_signals >= 2 else "LOW"

    return {
        "video_id": item.get("video_id"),
        "url": item.get("url"),
        "title": item.get("title"),
        "channel": item.get("channel"),
        "language": item.get("language"),
        "age_days": item.get("age_days"),
        "views": views,
        "score": total,
        "confidence": confidence,
        "components": {
            "absolute_scale_25": scale,
            "channel_outlier_25": outlier,
            "momentum_20": momentum,
            "cross_creator_replication_20": replication,
            "dark_trace_transferability_10": round(transferability, 2),
        },
        "evidence": {
            "outlier_ratio": ratio,
            "baseline_sample_size": baseline_n,
            "independent_channels": independent_channels,
            "languages": languages,
            "dated_24h_snapshot": has_momentum,
            "video_inspected": video_inspected,
            "source_verified": source_verified,
            "inspection_status": "INSPECTED" if video_inspected else "VIDEO_NOT_INSPECTED",
        },
    }


def rank_candidates(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ranked = [score_candidate(item) for item in candidates]
    return sorted(ranked, key=lambda x: (x["score"], x["views"]), reverse=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="JSON file containing candidate records")
    parser.add_argument("-o", "--output", type=Path, help="Output JSON report path")
    args = parser.parse_args()
    payload = json.loads(args.input.read_text(encoding="utf-8"))
    # Accept both a raw candidate array and the collector envelope.
    candidates = payload.get("candidates") if isinstance(payload, dict) else payload
    if not isinstance(candidates, list):
        raise SystemExit("Input must be a candidate JSON array or collector envelope with a candidates array")
    report = {
        "schema_version": "1.0",
        "method": "VIRAL_DNA_GLOBAL_OPPORTUNITY_SCORE",
        "candidate_count": len(candidates),
        "ranked": rank_candidates(candidates),
    }
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8")
    else:
        print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
