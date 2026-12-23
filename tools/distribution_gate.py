#!/usr/bin/env python3
"""Fail-closed validator for FOX MEDIA platform release manifests.

This tool validates release metadata AND the bytes of every referenced file. It never uploads, schedules, or publishes.
Standard-library only.

Approval is bound to file content: each asset declares "sha256" and "size_bytes", both are checked against the file on
disk, and both are covered by the approval digest. Every approve/validate attempt is appended to a hash-chained audit log.
An approved release is accepted only with --expect-record HASH: the hash printed by --approve, kept by the owner outside
this folder. Without it a rewritten manifest plus a rewritten log would look valid.

TRUST BOUNDARIES. "approved_by" is a label typed by whoever runs the command. It is NOT an identity and nothing here
signs anything. The tool cannot tell the owner from anyone else who can run it. The expected record hash protects only if
it is kept and typed by a person who did not get it from this folder. A file changed after validation is caught only by
validating again (do it right before the manual upload).
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import stat
import sys
import tempfile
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


def verify_file(asset: dict, base_dir: Path) -> list[str]:
    """Check the real file behind one asset. Any doubt or read error is a refusal."""
    name = asset.get("file")
    if not isinstance(name, str) or not name.strip():
        return []  # reported as a missing field by the caller
    rel = Path(name)
    if rel.is_absolute() or ".." in rel.parts:
        return ["file must be a relative path inside the release folder"]
    want_sha, want_size = asset.get("sha256"), asset.get("size_bytes")
    errors = []
    if not isinstance(want_sha, str) or not SHA256_RE.match(want_sha):
        errors.append("sha256 is required (64 lowercase hex characters)")
    if type(want_size) is not int or want_size <= 0:
        errors.append("size_bytes is required (positive integer)")
    try:
        base = base_dir.resolve(strict=True)
        path = base / rel
        if path.is_symlink() or path.resolve(strict=True) != path:
            return errors + ["file must not be a symlink"]
        if not stat.S_ISREG(path.stat().st_mode):
            return errors + ["file is not a regular file"]
        digest, size = hashlib.sha256(), 0
        with path.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                digest.update(chunk)
                size += len(chunk)
    except (OSError, RuntimeError, ValueError) as exc:
        return errors + [f"file cannot be read: {type(exc).__name__}"]
    if size == 0:
        errors.append("file is empty")
    if type(want_size) is int and size != want_size:
        errors.append("file size does not match size_bytes")
    if isinstance(want_sha, str) and digest.hexdigest() != want_sha:
        errors.append("file content does not match sha256")
    return errors


def _record_hash(record: dict) -> str:
    return canonical_digest({k: v for k, v in record.items() if k != "hash"})


def read_audit(log: Path) -> list[dict]:
    """Return the audit records; raise ValueError if the log or its hash chain is damaged."""
    if not log.exists():
        return []
    records, prev = [], "GENESIS"
    for number, line in enumerate(log.read_text(encoding="utf-8").splitlines(), 1):
        record = json.loads(line)
        if not isinstance(record, dict) or record.get("prev") != prev or record.get("hash") != _record_hash(record):
            raise ValueError(f"audit log damaged at line {number}")
        prev = record["hash"]
        records.append(record)
    return records


def append_audit(log: Path, action: str, data: dict, errors: list[str]) -> None:
    records = read_audit(log)
    approval = data.get("approval") if isinstance(data.get("approval"), dict) else {}
    record = {
        "ts": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "action": action,
        "release_id": data.get("release_id"),
        "digest": canonical_digest(data),
        "files": [[a.get("file"), a.get("sha256")] for a in data.get("assets") or [] if isinstance(a, dict)],
        "approved_by": approval.get("approved_by"),
        "approved_at": approval.get("approved_at"),
        "result": "BLOCKED" if errors else "OK",
        "errors": errors,
        "prev": records[-1]["hash"] if records else "GENESIS",
    }
    record["hash"] = _record_hash(record)
    with log.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n")
        fh.flush()
        os.fsync(fh.fileno())


def check_approval_record(data: dict, log: Path, expect_record: str | None) -> list[str]:
    """An approved manifest is valid only if the audit log holds the matching approve record."""
    try:
        records = read_audit(log)
    except (OSError, ValueError) as exc:
        return [f"approval record cannot be trusted: {exc}"]
    approval = data.get("approval") or {}
    approvals = [r for r in records if r["action"] == "approve" and r["result"] == "OK" and r["release_id"] == data.get("release_id")]
    if not approvals:
        return ["no matching approve record in the audit log"]
    latest = approvals[-1]  # an older approval of the same release is superseded and cannot be reused
    if (latest["digest"], latest["approved_by"], latest["approved_at"]) != (
            canonical_digest(data), approval.get("approved_by"), approval.get("approved_at")):
        return ["no matching approve record: the manifest is not the latest approval of this release"]
    if not expect_record:
        return ["expected approval record hash not given (--expect-record)"]
    if latest["hash"] != expect_record:
        return ["approval record does not match the expected hash"]
    return []


def validate_manifest(data: dict, base_dir: Path | None = None, audit_log: Path | None = None,
                      expect_record: str | None = None) -> list[str]:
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
        # The declared flag above is never enough: the file itself is read.
        if base_dir is None:
            errors.append(f"assets[{i}] cannot be verified: no release folder given")
        else:
            errors.extend(f"assets[{i}] {e}" for e in verify_file(asset, Path(base_dir)))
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
            if audit_log is None:
                errors.append("approval cannot be verified: no audit log given")
            else:
                errors.extend(check_approval_record(data, Path(audit_log), expect_record))
    elif data.get("approval") is not None:
        errors.append("approval must be absent until the exact release is explicitly approved")
    return errors


def approve(manifest: Path, data: dict, base_dir: Path, log: Path, approved_by: str) -> list[str]:
    errors = []
    if not isinstance(data, dict) or data.get("status") != "AWAITING_OWNER_APPROVAL" or data.get("approval") is not None:
        errors.append("only a release in AWAITING_OWNER_APPROVAL without an approval can be approved")
    if not approved_by.strip():
        errors.append("--approved-by is required")
    errors += validate_manifest(data, base_dir)
    if not isinstance(data, dict):
        return errors
    if errors:
        append_audit(log, "approve", data, errors)
        return errors
    approved = dict(data, status="APPROVED_FOR_MANUAL_PUBLISH")
    approved["approval"] = {
        "approved": True,
        "approved_by": approved_by,
        "approved_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "release_digest": canonical_digest(approved),
        "target_platforms": sorted(a["platform"] for a in approved["assets"]),
    }
    append_audit(log, "approve", approved, [])  # record first: a manifest without a record is refused
    fd, tmp = tempfile.mkstemp(dir=manifest.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(approved, fh, indent=2, ensure_ascii=False)
    os.replace(tmp, manifest)
    return []


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--digest", action="store_true", help="print content digest for owner review")
    parser.add_argument("--base-dir", type=Path, help="folder that asset paths are relative to (default: manifest folder)")
    parser.add_argument("--audit-log", type=Path, help="default: <manifest>.audit.jsonl")
    parser.add_argument("--approve", action="store_true", help="record the owner's approval of this exact release")
    parser.add_argument("--approved-by", default="", help="a label only; it does not identify anyone")
    parser.add_argument("--expect-record", help="approval record hash printed by --approve and kept outside this folder")
    args = parser.parse_args()
    base = args.base_dir or args.manifest.parent
    log = args.audit_log or args.manifest.with_name(args.manifest.name + ".audit.jsonl")
    try:
        data = json.loads(args.manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"BLOCKED: cannot read valid JSON manifest: {exc}", file=sys.stderr)
        return 2
    try:
        if args.approve:
            errors = approve(args.manifest, data, base, log, args.approved_by)
        else:
            errors = validate_manifest(data, base, log, args.expect_record)
            if isinstance(data, dict) and data.get("status") == "APPROVED_FOR_MANUAL_PUBLISH":
                append_audit(log, "validate", data, errors)
    except (OSError, ValueError) as exc:
        errors = [f"audit log cannot be used: {exc}"]
    if errors:
        print("\n".join(f"BLOCKED: {e}" for e in errors), file=sys.stderr)
        return 1
    if args.approve:
        print(f"APPROVAL RECORD: {read_audit(log)[-1]['hash']}")
        print("Keep this hash outside the release folder; it is required to validate the approved release.")
        print('"approved_by" is a label, not a verified identity.')
    if args.digest:
        print(canonical_digest(data))
    print("VALIDATED: metadata and file content checked; no upload or publication performed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
