"""FM-AUDIT-EXPORT v1.2.1 — integrity layer (reference implementation for FM-DELTA-001-R1.1).

STATUS: evidence/prototype code. Using it as the operational FOX DELTA component is NOT authorized
(owner directive 21.12.2026). Nothing here promotes a baseline, merges, publishes or talks to a network.

Contents
  canonical_json / manifest_digest / seal_manifest / verify_manifest_seal   — canonical manifest
  git_snapshot / snapshot_still_current                                     — Git state of the scope
  split_parts / parse_part / verify_parts                                   — paste parts for ChatGPT
  check_stale / check_evidence_fresh                                        — STALE and old-evidence guard
  History (append / verify)                                                 — hash-chained audit history
  required_mode / check_deep_complete / can_promote_baseline                — escalation and gates
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import subprocess
from pathlib import Path

SEAL_FIELD = "manifest_sha256"


# ---------------------------------------------------------------- canonical manifest
def canonical_json(obj) -> bytes:
    """Deterministic JSON: sorted keys, no whitespace, UTF-8, no NaN/Infinity."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def manifest_digest(manifest: dict) -> str:
    body = {k: v for k, v in manifest.items() if k != SEAL_FIELD}
    return sha256_bytes(canonical_json(body))


def seal_manifest(manifest: dict) -> dict:
    manifest[SEAL_FIELD] = manifest_digest(manifest)
    return manifest


def verify_manifest_seal(manifest: dict) -> bool:
    return manifest.get(SEAL_FIELD) == manifest_digest(manifest)


# ---------------------------------------------------------------- git snapshot
def _git(repo: Path, *args) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout


def git_snapshot(repo: Path, scope: list[str] | None = None) -> dict:
    """Commit, branch HEAD, and every tracked-modified / staged / untracked / ignored path inside the scope."""
    repo = Path(repo)
    scope = scope or ["."]
    head = _git(repo, "rev-parse", "HEAD").strip()
    branch = _git(repo, "rev-parse", "--abbrev-ref", "HEAD").strip()
    status = _git(repo, "status", "--porcelain=v1", "-z", "--untracked-files=all", "--ignored", "--", *scope)
    modified, staged, untracked, ignored = [], [], [], []
    for item in [x for x in status.split("\x00") if x]:
        code, path = item[:2], item[3:]
        if code == "??":
            untracked.append(path)
        elif code == "!!":
            ignored.append(path)
        else:
            if code[0] not in (" ", "?"):
                staged.append(path)
            if code[1] not in (" ", "?"):
                modified.append(path)
    tracked = [x for x in _git(repo, "ls-files", "-z", "--", *scope).split("\x00") if x]
    tree = {}
    for line in _git(repo, "ls-tree", "-r", "-z", "HEAD", "--", *scope).split("\x00"):
        if line:
            meta, path = line.split("\t", 1)
            tree[path] = meta.split()[2]
    clean = not (modified or staged or untracked)
    return {"repo": str(repo), "scope": scope, "commit": head, "branch": branch, "branch_head": head,
            "tracked_count": len(tracked), "tree_blobs": tree, "modified": sorted(modified), "staged": sorted(staged),
            "untracked": sorted(untracked), "ignored": sorted(ignored), "clean": clean,
            "taken_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}


def snapshot_still_current(repo: Path, snap: dict) -> tuple[bool, str]:
    """Re-take the snapshot and compare. Any difference means files moved under us (TOCTOU) or HEAD moved."""
    now = git_snapshot(repo, snap["scope"])
    for k in ("commit", "branch", "modified", "staged", "untracked", "ignored", "tree_blobs"):
        if now[k] != snap[k]:
            return False, f"{k} changed since snapshot"
    return True, "unchanged"


# ---------------------------------------------------------------- paste parts
END_MARK = "\n⟦END OF PART BODY⟧"
PART_HEADER = re.compile(
    r"^ЧАСТЬ (?P<i>\d+) ИЗ (?P<n>\d+) \| package (?P<pkg>[A-Za-z0-9._\-]+) \| full_sha256 (?P<full>[0-9a-f]{64}) \| part_sha256 (?P<part>[0-9a-f]{64})\n")


def split_parts(package_id: str, text: str, cap: int = 12000, boundary=r"(?m)^(?=#{1,3} |@@ )") -> list[str]:
    """Split text at headings/diff hunks into parts whose TOTAL length (header + body + footer) <= cap.
    Bodies concatenated in order reproduce `text` byte for byte."""
    full_sha = sha256_bytes(text.encode("utf-8"))
    head_len = len(f"ЧАСТЬ 99 ИЗ 99 | package {package_id} | full_sha256 {'0' * 64} | part_sha256 {'0' * 64}\n")
    foot_len = 140
    budget = cap - head_len - foot_len
    pieces = [p for p in re.split(boundary, text) if p]
    bodies, cur = [], ""
    for p in pieces:
        while len(p) > budget:  # a single block larger than the budget: hard split on a line boundary
            cut = p.rfind("\n", 0, budget) + 1 or budget
            if cur:
                bodies.append(cur); cur = ""
            bodies.append(p[:cut]); p = p[cut:]
        if len(cur) + len(p) > budget and cur:
            bodies.append(cur); cur = ""
        cur += p
    if cur:
        bodies.append(cur)
    n = len(bodies)
    parts = []
    for i, b in enumerate(bodies, 1):
        h = f"ЧАСТЬ {i} ИЗ {n} | package {package_id} | full_sha256 {full_sha} | part_sha256 {sha256_bytes(b.encode('utf-8'))}\n"
        foot = ("\n\n--- Конец части {i} из {n}. Ответь только «принято {i}/{n}» и жди следующую часть.".format(i=i, n=n)
                if i < n else "\n\n--- Последняя часть {i} из {n}. Выполни AUDITOR TASK.".format(i=i, n=n))
        parts.append(h + b + END_MARK + foot)
    return parts


def parse_part(text: str) -> dict:
    text = text.replace("\r\n", "\n")  # copy/paste on phones may turn LF into CRLF
    m = PART_HEADER.match(text)
    if not m:
        raise ValueError("missing or malformed part header")
    body = text[m.end():]
    if END_MARK not in body:
        raise ValueError("missing end-of-body marker (part truncated?)")
    body = body[:body.rindex(END_MARK)]
    return {"i": int(m["i"]), "n": int(m["n"]), "pkg": m["pkg"], "full": m["full"], "part": m["part"], "body": body}


def verify_parts(texts: list[str], expected_package: str | None = None) -> dict:
    """Check headers, package id, count, order, duplicates, missing parts, per-part hash and whole-package hash."""
    res = {"status": "FAIL", "errors": [], "order_ok": True, "count": len(texts)}
    try:
        parts = [parse_part(t) for t in texts]
    except ValueError as e:
        res["errors"].append(str(e)); return res
    pk = {p["pkg"] for p in parts}; ns = {p["n"] for p in parts}; fulls = {p["full"] for p in parts}
    if len(pk) != 1 or (expected_package and pk != {expected_package}):
        res["errors"].append(f"package id mismatch: {sorted(pk)}")
    if len(ns) != 1 or len(fulls) != 1:
        res["errors"].append("parts disagree on total count or full hash")
    n = max(ns) if ns else 0
    idx = [p["i"] for p in parts]
    if idx != sorted(idx):
        res["order_ok"] = False
        res["errors"].append(f"parts out of order: {idx}")
    dup = sorted({i for i in idx if idx.count(i) > 1})
    if dup:
        res["errors"].append(f"duplicate parts: {dup}")
    missing = sorted(set(range(1, n + 1)) - set(idx))
    if missing:
        res["errors"].append(f"missing parts: {missing}")
    for p in parts:
        if sha256_bytes(p["body"].encode("utf-8")) != p["part"]:
            res["errors"].append(f"part {p['i']} modified (part hash mismatch)")
    if not res["errors"]:
        whole = "".join(p["body"] for p in sorted(parts, key=lambda x: x["i"]))
        if sha256_bytes(whole.encode("utf-8")) != fulls.pop():
            res["errors"].append("reassembled package hash mismatch")
        else:
            res["status"] = "PASS"
            res["reassembled_sha256"] = sha256_bytes(whole.encode("utf-8"))
    return res


# ---------------------------------------------------------------- STALE / evidence freshness
def check_stale(repo: Path, package: dict) -> dict:
    """package: {"new_commit", "branch", "snapshot_taken_utc"}. STALE if the branch moved after packaging."""
    head = _git(Path(repo), "rev-parse", package["branch"]).strip()
    stale = head != package["new_commit"]
    return {"status": "STALE" if stale else "CURRENT", "branch_head_now": head, "package_commit": package["new_commit"]}


def check_evidence_fresh(package: dict, evidence: list[dict]) -> list[dict]:
    """Every evidence item must be produced for THIS package: same commit and, for file inputs,
    same input hash as the package manifest. Reused or older evidence -> STALE_EVIDENCE."""
    out = []
    want_inputs = package.get("inputs", {})
    if not isinstance(want_inputs, dict):
        want_inputs = {}
    required_inputs = package.get("required_evidence_inputs", list(want_inputs))
    if not isinstance(required_inputs, list) or not all(isinstance(p, str) for p in required_inputs):
        required_inputs = list(want_inputs)
    for e in evidence:
        st = "FRESH"
        why = []
        if not isinstance(e, dict) or not isinstance(e.get("id"), str) or not e["id"]:
            out.append({"id": None, "status": "STALE_EVIDENCE", "why": ["evidence record/id is malformed"]})
            continue
        target_commit = package.get("new_commit")
        if not isinstance(target_commit, str) or not re.fullmatch(r"[0-9a-f]{40,64}", target_commit):
            st = "STALE_EVIDENCE"; why.append("package commit is missing or malformed")
        elif e.get("commit") != target_commit:
            st = "STALE_EVIDENCE"; why.append(f"evidence commit {str(e.get('commit'))[:7]} != package {target_commit[:7]}")
        got_inputs = e.get("inputs") if isinstance(e.get("inputs"), dict) else {}
        for path in required_inputs:
            expected_hash = want_inputs.get(path)
            if path not in got_inputs:
                st = "STALE_EVIDENCE"; why.append(f"required input {path} is missing")
            elif not isinstance(expected_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_hash):
                st = "STALE_EVIDENCE"; why.append(f"package input {path} has an invalid SHA-256")
            elif not isinstance(got_inputs[path], str) or not re.fullmatch(r"[0-9a-f]{64}", got_inputs[path]) or got_inputs[path] != expected_hash:
                st = "STALE_EVIDENCE"; why.append(f"input {path} hash is invalid or differs")
        for path, digest in got_inputs.items():
            if path not in want_inputs or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest) or digest != want_inputs[path]:
                st = "STALE_EVIDENCE"; why.append(f"unexpected or mismatched input {path}")
        produced = e.get("produced_utc")
        snapshot = package.get("snapshot_taken_utc", "")
        if not isinstance(produced, str) or not produced or produced < snapshot:
            st = "STALE_EVIDENCE"; why.append("missing/invalid timestamp or produced before the package snapshot")
        out.append({"id": e["id"], "status": st, "why": why})
    return out


# ---------------------------------------------------------------- hash-chained history
ACTORS = {
    "CLAUDE": {"package_built", "fix_claimed", "package_sent_for_review", "evidence_added", "stale_marked"},
    "AUDITOR": {"verdict"},
    "OWNER": {"verdict_relayed", "baseline_promoted", "risk_accepted", "decision"},
}
GENESIS = "0" * 64


class History:
    """Append-only JSONL. Each record: seq, prev_hash, actor, action, audit_id, commit, package_sha256,
    verdict, open_findings, owner_confirmation, at_utc, data, record_hash = sha256(canonical(record w/o hash))."""

    def __init__(self, path: Path, actor_verifier=None):
        self.path = Path(path)
        # Trusted integration must validate a signed, non-secret actor attestation.
        # A caller-supplied role string or owner_confirmation reference is not proof.
        self.actor_verifier = actor_verifier

    def records(self) -> list[dict]:
        if not self.path.exists():
            return []
        return [json.loads(l) for l in self.path.read_text(encoding="utf-8").splitlines() if l.strip()]

    def append(self, actor: str, action: str, *, audit_id: str, commit: str | None = None, package_sha256: str | None = None,
               verdict: str | None = None, open_findings: list | None = None, owner_confirmation: str | None = None,
               data: dict | None = None, at_utc: str | None = None, actor_proof=None) -> dict:
        if actor not in ACTORS or action not in ACTORS[actor]:
            raise PermissionError(f"actor {actor} may not perform {action}")
        if self.actor_verifier is None:
            raise PermissionError("actor identity is unverified: configure a trusted actor_verifier")
        try:
            authenticated = self.actor_verifier(actor, action, actor_proof, owner_confirmation)
        except Exception as e:
            raise PermissionError(f"actor identity verification failed: {type(e).__name__}") from e
        if authenticated is not True:
            raise PermissionError("actor identity/proof was not authenticated")
        if actor == "AUDITOR" and not owner_confirmation:
            raise PermissionError("an auditor verdict also needs the owner's relay reference")
        if action == "baseline_promoted" and not owner_confirmation:
            raise PermissionError("baseline promotion needs an owner confirmation reference")
        chk = self.verify()
        if chk["status"] != "PASS":
            raise ValueError(f"history chain broken, refusing to append: {chk['errors']}")
        recs = self.records()
        rec = {"seq": len(recs) + 1, "prev_hash": recs[-1]["record_hash"] if recs else GENESIS, "actor": actor,
               "action": action, "audit_id": audit_id, "commit": commit, "package_sha256": package_sha256,
               "verdict": verdict, "open_findings": open_findings or [], "owner_confirmation": owner_confirmation,
               "actor_proof": actor_proof, "identity_verified": True,
               "at_utc": at_utc or dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "data": data or {}}
        rec["record_hash"] = sha256_bytes(canonical_json(rec))
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
        return rec

    def verify(self) -> dict:
        errors, prev = [], GENESIS
        try:
            recs = self.records()
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            return {"status": "BROKEN", "errors": [f"unreadable history line: {e}"], "length": None, "head": None}
        for k, r in enumerate(recs, 1):
            if not isinstance(r, dict):
                errors.append(f"record {k}: not a JSON object"); prev = None; continue
            body = {x: y for x, y in r.items() if x != "record_hash"}
            if r.get("seq") != k:
                errors.append(f"record {k}: seq {r.get('seq')} (deleted or inserted record)")
            if r.get("prev_hash") != prev:
                errors.append(f"record {k}: prev_hash does not match record {k - 1}")
            try:
                computed_hash = sha256_bytes(canonical_json(body))
            except (TypeError, ValueError, RecursionError):
                computed_hash = None
                errors.append(f"record {k}: content is not canonical JSON")
            if computed_hash != r.get("record_hash"):
                errors.append(f"record {k}: content changed (hash mismatch)")
            actor, action = r.get("actor"), r.get("action")
            if not isinstance(actor, str) or not isinstance(action, str) or actor not in ACTORS or action not in ACTORS.get(actor, ()):
                errors.append(f"record {k}: actor/action not allowed")
            if (r.get("actor") == "AUDITOR" or r.get("action") == "baseline_promoted") and not r.get("owner_confirmation"):
                errors.append(f"record {k}: {r.get('action')} without owner confirmation")
            if r.get("identity_verified") is not True:
                errors.append(f"record {k}: actor identity was not externally verified")
            if self.actor_verifier is None:
                errors.append(f"record {k}: no trusted actor_verifier configured for re-verification")
            else:
                try:
                    ok = self.actor_verifier(r.get("actor"), r.get("action"), r.get("actor_proof"), r.get("owner_confirmation"))
                except Exception:
                    ok = False
                if ok is not True:
                    errors.append(f"record {k}: actor proof failed external re-verification")
            prev = r.get("record_hash")
        return {"status": "PASS" if not errors else "BROKEN", "errors": errors, "length": len(recs),
                "head": prev}


# ---------------------------------------------------------------- escalation and gates
SECURITY_PATHS = re.compile(r"(scan|secret|exclude|credential|integrity|verify|recovery|permission|fmae_)", re.I)


def required_mode(requested: str, *, baseline: dict, changes: list[dict], deltas_since_deep: int = 0,
                  touches_owner_decisions: bool = False, fits_parts: bool = True, release_event: bool = False) -> dict:
    """changes: [{"path", "lines"}]. Returns {"mode", "reasons"} — never lower than requested."""
    order = ["DELTA", "DEEP", "RELEASE"]
    reasons = []
    if release_event:
        reasons.append("release event (merge/deploy/publish/READY)")
    if baseline.get("verdict") != "PASS":
        reasons.append(f"baseline verdict {baseline.get('verdict')}")
    if any(f["severity"] in ("P0", "P1") and f["state"] not in ("VERIFIED_CLOSED", "ACCEPTED_RISK", "WONT_FIX")
           for f in baseline.get("findings", [])):
        reasons.append("open P0/P1 finding in baseline")
    if any(SECURITY_PATHS.search(c["path"]) for c in changes):
        reasons.append("security-critical path changed")
    if sum(c.get("lines", 0) for c in changes) > 400 or len(changes) > 15:
        reasons.append(">400 changed lines or >15 files")
    if deltas_since_deep > 3:
        reasons.append(">3 DELTA audits since last DEEP")
    if touches_owner_decisions:
        reasons.append("owner decisions / NOCT identity touched")
    if not fits_parts:
        reasons.append("does not fit 3 parts")
    mode = requested
    if release_event:
        mode = "RELEASE"
    elif reasons and order.index(mode) < 1:
        mode = "DEEP"
    return {"mode": mode, "reasons": reasons}


def check_deep_complete(package: dict) -> dict:
    """DEEP requires real SHA-256 values and matching source bytes for every critical change."""
    missing = []
    changes, full_sources, checksums = package.get("changes"), package.get("full_sources"), package.get("checksums")
    if not isinstance(changes, list):
        changes = []; missing.append("changes list")
    if not isinstance(full_sources, dict):
        full_sources = {}; missing.append("full_sources mapping")
    if not isinstance(checksums, dict):
        checksums = {}; missing.append("checksums mapping")
    for c in changes:
        if not isinstance(c, dict) or not isinstance(c.get("path"), str) or not c["path"]:
            missing.append("malformed change record"); continue
        path = c["path"]
        if c.get("status") != "D":
            digest = checksums.get(path)
            valid_digest = isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest)
            if not valid_digest:
                missing.append(f"valid SHA-256 checksum of {path}")
            if c.get("critical"):
                source = full_sources.get(path)
                if not isinstance(source, str) or not source:
                    missing.append(f"full source of {path}")
                elif valid_digest and sha256_bytes(source.encode("utf-8")) != digest:
                    missing.append(f"source/checksum mismatch for {path}")
    if not isinstance(package.get("diff"), str) or not package["diff"].strip():
        missing.append("diff")
    if not isinstance(package.get("test_output"), str) or not package["test_output"].strip():
        missing.append("test output")
    return {"status": "COMPLETE" if not missing else "INCOMPLETE", "missing": missing}


def can_promote_baseline(verdict: str, findings: list[dict], owner_confirmation: str | None,
                         *, owner_verifier=None, owner_proof=None) -> dict:
    """Eligibility check; owner confirmation must be authenticated by a trusted external verifier."""
    why = []
    if verdict not in ("PASS", "CONDITIONAL"):
        why.append(f"verdict {verdict}")
    open_hi = [f["id"] for f in findings if f["severity"] in ("P0", "P1")
               and f["state"] not in ("VERIFIED_CLOSED", "ACCEPTED_RISK", "WONT_FIX")]
    if open_hi:
        why.append(f"open P0/P1: {open_hi}")
    if not owner_confirmation:
        why.append("no owner confirmation")
    if owner_verifier is None:
        why.append("no trusted owner confirmation verifier")
    else:
        try:
            authenticated = owner_verifier(owner_confirmation, owner_proof)
        except Exception:
            authenticated = False
        if authenticated is not True:
            why.append("owner confirmation was not authenticated")
    return {"allowed": not why, "why": why}
