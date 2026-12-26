"""Safe local artifact verification after provider-side transfer."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .checkpoint import sha256_file


@dataclass(frozen=True)
class ArtifactVerification:
    valid: bool
    reason: str
    sha256: str | None = None
    size_bytes: int = 0


def verify_artifact(root: str | Path, relative_path: str, expected_sha256: str,
                    min_size_bytes: int = 1, max_size_bytes: int = 2_000_000_000
                    ) -> ArtifactVerification:
    base = Path(root).resolve(strict=True)
    rel = Path(relative_path)
    if rel.is_absolute() or not relative_path or any(part in ("..", "") for part in rel.parts):
        return ArtifactVerification(False, "path must be a non-empty relative path without traversal")
    candidate = base / rel
    try:
        # Reject symlinks in every component before resolving.
        current = base
        for part in rel.parts:
            current = current / part
            if current.is_symlink():
                return ArtifactVerification(False, "symbolic links are not accepted")
        resolved = candidate.resolve(strict=True)
        resolved.relative_to(base)
    except (OSError, ValueError):
        return ArtifactVerification(False, "artifact is missing or escapes the staging root")
    if not resolved.is_file():
        return ArtifactVerification(False, "artifact is not a regular file")
    size = resolved.stat().st_size
    if size < min_size_bytes or size > max_size_bytes:
        return ArtifactVerification(False, "artifact size is outside configured bounds", size_bytes=size)
    if len(expected_sha256) != 64 or any(c not in "0123456789abcdefABCDEF" for c in expected_sha256):
        return ArtifactVerification(False, "expected SHA-256 digest is malformed", size_bytes=size)
    actual = sha256_file(resolved)
    if actual.lower() != expected_sha256.lower():
        return ArtifactVerification(False, "SHA-256 mismatch", actual, size)
    return ArtifactVerification(True, "artifact verified", actual, size)
