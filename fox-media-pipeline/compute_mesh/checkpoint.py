"""Checkpoint and artifact integrity helpers."""
from __future__ import annotations

import hashlib
from pathlib import Path


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_checkpoint(path: str | Path, expected_sha256: str) -> bool:
    candidate = Path(path)
    if not candidate.is_file() or candidate.stat().st_size == 0:
        return False
    return sha256_file(candidate).lower() == expected_sha256.lower()
