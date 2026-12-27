#!/usr/bin/env python3
"""Normalize VIRAL DNA public-source exports into a deduplicated candidate feed.

This module intentionally performs no network access or scraping. Source adapters
must supply observed fields and capture timestamps; missing evidence stays missing.
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


def parse_time(value: str) -> datetime:
    if not isinstance(value, str) or not value:
        raise ValueError("captured_at/published_at must be an ISO-8601 string")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("timestamps must include a timezone")
    return parsed.astimezone(timezone.utc)


def validate_record(row: dict[str, Any], index: int) -> dict[str, Any]:
    if not isinstance(row, dict):
        raise ValueError(f"record[{index}] must be an object")
    video_id = row.get("video_id")
    if not isinstance(video_id, str) or not VIDEO_ID_RE.fullmatch(video_id):
        raise ValueError(f"record[{index}].video_id must be an 11-character YouTube ID")
    for key in ("source", "captured_at", "url"):
        if not isinstance(row.get(key), str) or not row[key].strip():
            raise ValueError(f"record[{index}].{key} is required")
    captured = parse_time(row["captured_at"])
    published = parse_time(row["published_at"]) if row.get("published_at") else None
    views = row.get("views")
    if views is not None and (isinstance(views, bool) or not isinstance(views, int) or views < 0):
        raise ValueError(f"record[{index}].views must be a non-negative integer or null")
    snapshots = row.get("snapshots", [])
    if not isinstance(snapshots, list):
        raise ValueError(f"record[{index}].snapshots must be an array")
    clean_snapshots = []
    for snap in snapshots:
        if not isinstance(snap, dict) or not isinstance(snap.get("views"), int) or snap["views"] < 0:
            raise ValueError(f"record[{index}] contains an invalid snapshot")
        clean_snapshots.append({
            "captured_at": parse_time(snap.get("captured_at")).isoformat(),
            "views": snap["views"],
        })
    result = dict(row)
    result["captured_at"] = captured.isoformat()
    result["published_at"] = published.isoformat() if published else None
    result["snapshots"] = clean_snapshots
    return result


def normalize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_id: dict[str, dict[str, Any]] = {}
    for i, raw in enumerate(rows):
        row = validate_record(raw, i)
        key = row["video_id"]
        existing = by_id.get(key)
        if existing is None:
            by_id[key] = row
            continue
        # Newer observations update only fields they actually contain.
        merged = dict(existing)
        merged.update({key: value for key, value in row.items() if value is not None})
        merged["snapshots"] = sorted(
            { (s["captured_at"], s["views"]): s
              for s in existing["snapshots"] + row["snapshots"] }.values(),
            key=lambda s: s["captured_at"],
        )
        sources = set(existing.get("observed_sources", [existing["source"]]))
        sources.add(row["source"])
        merged["observed_sources"] = sorted(sources)
        # Keep the latest observed metadata, but never replace a known count with null.
        if row.get("views") is None:
            merged["views"] = existing.get("views")
        by_id[key] = merged
    candidates = sorted(by_id.values(), key=lambda x: (x["captured_at"], x["video_id"]))
    return {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "candidate_count": len(candidates),
        "input_record_count": len(rows),
        "deduplicated_count": len(rows) - len(candidates),
        "candidates": candidates,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="JSON array of source observations")
    parser.add_argument("-o", "--output", type=Path, help="Normalized JSON output")
    args = parser.parse_args()
    rows = json.loads(args.input.read_text(encoding="utf-8"))
    if not isinstance(rows, list):
        raise SystemExit("Input must be a JSON array")
    result = normalize(rows)
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8")
    else:
        print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
