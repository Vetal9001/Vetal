#!/usr/bin/env python3
"""Fail-closed validator for FOX MEDIA platform release manifests.

This tool validates and packages metadata only. It never uploads, schedules, or publishes.
Standard-library only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

PLATFORMS = {
    "youtube_shorts", "youtube_longform", "tiktok", "instagram_reels",
    "telegram_channel", "telegram_group",
}
STATUSES = {"DRAFT", "VALIDATED", "QC_PASSED", "AWAITING_OWNER_APPROVAL",
            "APPROVED_FOR_MANUAL_PUBLISH"}
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def canonical_digest(data: dict) -> str:
    payload = {k: v for k, v in data.items() if k != "approval"}
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return hashlib.sha256(encoded).hexdigest()


def validate_manifest(data: dict) -> list[str]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["manifest must be a JSON object"]
    if not data.get("release_id") or not isinstance(data["release_id"], str):
        errors.append("release_id is required")
    if not isinstance(data.get("assets"), list) or not data["assets"]:
        errors.append("assets must be a non-empty list")
        assets = []
    else:
        assets = data["assets"]
    seen = set()
    for i, asset in enumerate(assets):
        if not isinstance(asset, dict):
            errors.append(f"assets[{i}] must be an object")
            continue
        platform = asset.get("platform")
        if platform not in PLATFORMS:
            errors.append(f"assets[{i}].platform is unsupported")
        if platform in seen:
            errors.append(f"duplicate platform asset: {platform}")
        seen.add(platform)
        for field in ("file", "caption", "title", "source_dossier"):
            if not isinstance(asset.get(field), str) or not asset[field].strip():
                errors.append(f"assets[{i}].{field} is required")
        if asset.get("qc_status") != "PASS":
            errors.append(f"assets[{i}] QC must be PASS")
        if asset.get("rights_status") != "PASS":
            errors.append(f"assets[{i}] rights_status must be PASS")
        if asset.get("factual_status") != "PASS":
            errors.append(f"assets[{i}] factual_status must be PASS")
        if asset.get("file_exists") is not True:
            errors.append(f"assets[{i}] file_exists must be true")
    if data.get("status") not in STATUSES:
        errors.append("status is missing or unsupported")
    if data.get("status") in {"QC_PASSED", "AWAITING_OWNER_APPROVAL",
                              "APPROVED_FOR_MANUAL_PUBLISH"} and assets:
        if any(a.get("qc_status") != "PASS" for a in assets if isinstance(a, dict)):
            errors.append("release cannot advance with an asset that has not passed QC")
    if data.get("status") == "APPROVED_FOR_MANUAL_PUBLISH":
        approval = data.get("approval")
        if not isinstance(approval, dict) or approval.get("approved") is not True:
            errors.append("explicit owner approval is required")
        else:
            if approval.get("release_digest") != canonical_digest(data):
                errors.append("approval digest does not match exact release contents")
            if approval.get("target_platforms") != sorted(seen):
                errors.append("approval target_platforms must exactly match manifest platforms")
            if not isinstance(approval.get("approved_by"), str) or not approval["approved_by"].strip():
                errors.append("approval.approved_by is required")
            if not isinstance(approval.get("approved_at"), str) or not approval["approved_at"].strip():
                errors.append("approval.approved_at is required")
    elif data.get("approval") is not None:
        errors.append("approval must be absent until the exact release is explicitly approved")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--digest", action="store_true", help="print content digest for owner review")
    args = parser.parse_args()
    try:
        data = json.loads(args.manifest.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"BLOCKED: cannot read valid JSON manifest: {exc}", file=sys.stderr)
        return 2
    errors = validate_manifest(data)
    if errors:
        print("\n".join(f"BLOCKED: {e}" for e in errors), file=sys.stderr)
        return 1
    if args.digest:
        print(canonical_digest(data))
    print("VALIDATED: metadata only; no upload or publication performed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
