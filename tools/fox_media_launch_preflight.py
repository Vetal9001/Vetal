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
        match = re.fullmatch(r"(\\d{1,3})(?:\\s*/\\s*100)?", raw)
        if match:
            return float(match.group(1))
    audit = row.get("chatgpt_audit", "")
    match = re.search(r"REVISION\\s+(\\d{1,3})", audit, re.I)
    if match:
        return float(match.group(1))
    return None

