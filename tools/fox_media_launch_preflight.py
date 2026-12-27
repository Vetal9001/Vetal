#!/usr/bin/env python3
"""Read-only, offline release preflight for FOX MEDIA registry entries.

This tool never renders, uploads, publishes, changes accounts, or accesses network services.
It reports BLOCKED whenever release evidence is absent.
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import re
import shutil
from pathlib import Path

DEFAULT_REGISTRY = Path("fox-media-pipeline/registry.csv")
DEFAULT_RENDERER = Path("fox-media-pipeline/pipeline/fox_ink_render.py")
DEFAULT_INK = Path("fox-media-pipeline/pipeline/ink.py")
DEFAULT_GEO = Path("/tmp/geo/land50.geojson")
DEFAULT_MODEL = Path("/tmp/kokoro/kokoro-v1.0.onnx")
DEFAULT_VOICES = Path("/tmp/kokoro/voices-v1.0.bin")
REQUIRED_PYTHON = ("numpy", "PIL", "onnx", "onnxruntime", "kokoro_onnx", "pocketsphinx")


def _score(row: dict[str, str]) -> float | None:
    raw = row.get("content_score", "").strip()
    if raw and raw.lower() not in {"not self-scored", "n/a", "pending"}:
        match = re.fullmatch(r"(\d{1,3})(?:\s*/\s*100)?", raw)
        if match:
            return float(match.group(1))
    audit = row.get("chatgpt_audit", "")
    match = re.search(r"REVISION\s+(\d{1,3})", audit, re.I)
    if match:
        return float(match.group(1))
    return None


def _check_path(root: Path, value: str) -> bool:
    if not value:
        return False
    candidate = Path(value)
    return (candidate if candidate.is_absolute() else root / candidate).is_file()


def inspect_registry(root: Path, registry_path: Path = DEFAULT_REGISTRY) -> dict:
    path = root / registry_path
    if not path.is_file():
        return {"status": "BLOCKED", "reason": "registry_missing", "items": []}

    items = []
    with path.open(newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            checks = {
                "script_exists": _check_path(root, f"fox-media-pipeline/scripts/{row.get('id', '')}.json"),
                "export_exists": _check_path(root, row.get("file", "")),
                "technical_qc_pass": row.get("tech_qc", "").strip().upper() == "PASS",
                "editorial_score_at_least_85": (_score(row) or 0) >= 85,
                "owner_approval_recorded": row.get("owner_approval", "").strip().lower() in {"approved", "yes"},
            }
            items.append({
                "id": row.get("id", ""),
                "title": row.get("title", ""),
                "status": "ELIGIBLE_FOR_OWNER_REVIEW" if all(checks.values()) else "BLOCKED",
                "editorial_score": _score(row),
                "checks": checks,
                "failed_gates": [name for name, passed in checks.items() if not passed],
            })
    return {
        "status": "PASS" if items and all(x["status"] == "ELIGIBLE_FOR_OWNER_REVIEW" for x in items) else "BLOCKED",
        "items": items,
    }


def inspect_environment(root: Path) -> dict:
    ink_path = root / DEFAULT_INK
    font_dir = None
    if ink_path.is_file():
        match = re.search(r'^FONTS\s*=\s*["\']([^"\']+)["\']', ink_path.read_text(encoding="utf-8"), re.M)
        if match:
            font_dir = Path(match.group(1))
    required_fonts = ("SpecialElite-Regular.ttf", "Oswald.ttf")
    font_checks = {name: bool(font_dir and (font_dir / name).is_file()) for name in required_fonts}
    commands = {name: shutil.which(name) is not None for name in ("ffmpeg", "ffprobe")}
    modules = {}
    for name in REQUIRED_PYTHON:
        try:
            modules[name] = importlib.util.find_spec(name) is not None
        except (ImportError, ValueError, ModuleNotFoundError):
            modules[name] = False
    paths = {
        "renderer_exists": (root / DEFAULT_RENDERER).is_file(),
        "natural_earth_geojson_exists": DEFAULT_GEO.is_file(),
        "kokoro_model_exists": DEFAULT_MODEL.is_file(),
        "kokoro_voice_pack_exists": DEFAULT_VOICES.is_file(),
    }
    checks = {
        **{f"command_{k}": v for k, v in commands.items()},
        **{f"python_{k}": v for k, v in modules.items()},
        **{f"font_{k}": v for k, v in font_checks.items()},
        **paths,
    }
    return {
        "status": "PASS" if all(checks.values()) else "BLOCKED",
        "checks": checks,
        "failed_gates": [name for name, passed in checks.items() if not passed],
    }


def build_report(root: Path) -> dict:
    registry = inspect_registry(root)
    environment = inspect_environment(root)
    return {
        "suite": "FOX_MEDIA_LAUNCH_PREFLIGHT",
        "mode": "READ_ONLY_OFFLINE",
        "status": "PASS" if registry["status"] == environment["status"] == "PASS" else "BLOCKED",
        "registry": registry,
        "environment": environment,
        "side_effects": "NONE",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--json", action="store_true", help="emit compact JSON")
    args = parser.parse_args()
    report = build_report(args.repo_root.resolve())
    if args.json:
        print(json.dumps(report, sort_keys=True))
    else:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
