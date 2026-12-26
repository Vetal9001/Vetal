"""FM-AUDIT-EXPORT 1.3 — integrity layer (reference implementation for FM-DELTA-001-R1.2).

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
import os
import subprocess
from pathlib import Path, PurePosixPath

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
    bad_idx = [f"{p['i']}/{p['n']}" for p in parts if not (1 <= p["i"] <= p["n"]) or p["n"] < 1 or p["n"] > 99]
    if bad_idx:
        res["errors"].append(f"invalid part index/count: {bad_idx}")
    if len(ns) == 1 and len(parts) != next(iter(ns)):
        res["errors"].append(f"{len(parts)} parts supplied but headers declare {next(iter(ns))}")
    if len(pk) != 1 or (expected_package and pk != {expected_package}):
        res["errors"].append(f"package id mismatch: {sorted(pk)}")
    if len(ns) != 1 or len(fulls) != 1:
        res["errors"].append("parts disagree on total count or full hash")
    n = max(ns) if ns else 0
    idx = [p["i"] for p in parts]
    if not parts:
        res["errors"].append("no parts supplied")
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


RUNNER_SIGNATURES = [
    re.compile(r"(?m)^Ran \d+ tests? in \d+(\.\d+)?s\s*$[\s\S]*^(OK|FAILED)\b"),          # unittest
    re.compile(r"(?m)^TEST LAB: \d+ checks recorded, \d+ PASS, \d+ FAIL; unittest: ran \d+"),  # test_lab
    re.compile(r"(?m)^VERIFY \S+\n  INTEGRITY: (PASS|FAIL)"),                                  # export.py --verify
    re.compile(r"(?m)^STATUS: (PASS|PASS_WITH_WARNINGS|BLOCKED_SECRET|FAIL|INCOMPLETE)\s*$"),   # export.py run
]
PLACEHOLDER_PROOF = re.compile(r"(?i)^\s*(ok|pass(ed)?|all tests pass(ed)?|tests? pass(ed)?|success|done|green|"
                               r"see (above|attached|log)|n/?a|tbd|todo|\.\.\.|<[^>]*>|\[[^\]]*\])\s*\.?\s*$")


def _ts(v):
    try:
        t = dt.datetime.fromisoformat(str(v))
        return t if t.tzinfo else None
    except ValueError:
        return None


_COMMIT_RE = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
_SHA_RE = re.compile(r"[0-9a-f]{64}")


def check_evidence_fresh(package: dict, evidence: list[dict]) -> dict:
    """Every evidence item must have been produced for THIS package and must be real output.

    package: {"new_commit", "snapshot_taken_utc", "inputs": {path: sha256} (complete scope),
              "required_evidence": ["test_output", ...]}
    item:    {"id", "kind", "command", "commit", "produced_utc", "inputs": {path: sha256},
              "output": "<verbatim runner output>", "output_sha256"}
    Overall status: FRESH only if the list is non-empty, every item is FRESH and every required kind exists.
    MISSING (no evidence / required kind absent) · STALE_EVIDENCE (other commit, other or incomplete inputs,
    older than the snapshot) · INVALID (bad timestamp, placeholder text, output hash mismatch)."""
    items, status = [], "FRESH"
    want = package.get("inputs") or {}
    snap_t = _ts(package.get("snapshot_taken_utc"))
    rank = {"FRESH": 0, "STALE_EVIDENCE": 1, "MISSING": 2, "INVALID": 3}
    if not want:
        return {"status": "INVALID", "items": [], "why": ["package has no input list (scope hashes)"]}
    if not evidence:
        return {"status": "MISSING", "items": [], "why": ["no evidence supplied"]}
    for e in evidence:
        st, why = "FRESH", []
        if not isinstance(e, dict) or not isinstance(e.get("id"), str) or not e["id"]:
            items.append({"id": None, "kind": None, "status": "INVALID", "why": ["evidence record/id is malformed"]})
            status = "INVALID"
            continue

        def worse(s, w):
            nonlocal st
            why.append(w)
            if rank[s] > rank[st]:
                st = s
        target = package.get("new_commit")
        if not isinstance(target, str) or not _COMMIT_RE.fullmatch(target):  # from owner's 1.2.1 (1e834b5)
            worse("INVALID", "package commit is missing or malformed")
        elif e.get("commit") != target:
            worse("STALE_EVIDENCE", f"evidence commit {str(e.get('commit'))[:7]} != package {str(package.get('new_commit'))[:7]}")
        ins = e.get("inputs") if isinstance(e.get("inputs"), dict) else {}
        bad_hash = sorted(str(p) for p, h in list(want.items()) + list(ins.items())
                          if not isinstance(h, str) or not _SHA_RE.fullmatch(h))
        if bad_hash:  # placeholders such as "h1" or "not-a-sha256" never count as matching hashes (owner's 1.2.1)
            worse("INVALID", f"input hash is not a 64-hex SHA-256: {sorted(set(bad_hash))[:3]}")
        missing = sorted(set(want) - set(ins))
        if missing:
            worse("STALE_EVIDENCE", f"incomplete input coverage: {len(missing)} of {len(want)} inputs missing, e.g. {missing[:3]}")
        diff = sorted(p for p in set(want) & set(ins) if want[p] != ins[p])
        if diff:
            worse("STALE_EVIDENCE", f"input hashes differ: {diff[:3]}")
        extra = sorted(set(ins) - set(want))
        if extra:
            worse("STALE_EVIDENCE", f"inputs not in the package: {extra[:3]}")
        pt = _ts(e.get("produced_utc"))
        if pt is None or snap_t is None:
            worse("INVALID", "produced_utc / snapshot time missing or not ISO-8601 with time zone")
        elif pt < snap_t:
            worse("STALE_EVIDENCE", "produced before the package snapshot")
        out = e.get("output")
        if not isinstance(out, str) or not out.strip():
            worse("INVALID", "no verbatim output")
        else:
            if e.get("output_sha256") != sha256_bytes(out.encode("utf-8")):
                worse("INVALID", "output_sha256 does not match the output text")
            if PLACEHOLDER_PROOF.match(out) or not any(r.search(out) for r in RUNNER_SIGNATURES):
                worse("INVALID", "output is a placeholder / not recognisable runner output")
        items.append({"id": e.get("id"), "kind": e.get("kind"), "status": st, "why": why})
        if rank[st] > rank[status]:
            status = st
    kinds = {e.get("kind") for e in evidence}
    for k in package.get("required_evidence", ["test_output"]):
        if k not in kinds:
            if rank["MISSING"] > rank[status]:
                status = "MISSING"
            items.append({"id": None, "kind": k, "status": "MISSING", "why": [f"required evidence kind {k} absent"]})
    return {"status": status, "items": items}


# ---------------------------------------------------------------- hash-chained history
ACTORS = {
    "CLAUDE": {"package_built", "fix_claimed", "package_sent_for_review", "evidence_added", "stale_marked"},
    "AUDITOR": {"verdict"},
    "OWNER": {"verdict_relayed", "baseline_promoted", "risk_accepted", "decision"},
}
GENESIS = "0" * 64


# Owner decision only, after the independent audit of the Ed25519 verifier (R1.3). Until then every promotion is refused,
# even when all checks pass ("eligible").
BASELINE_PROMOTION_AUTHORIZED = False


class History:
    """Append-only JSONL. Each record: seq, prev_hash, actor, action, audit_id, commit, package_sha256,
    verdict, open_findings, owner_confirmation, at_utc, data, record_hash = sha256(canonical(record w/o hash))."""

    def __init__(self, path: Path, actor_verifier=None):
        self.path = Path(path)
        # 1.2.1: a trusted integration must validate an external, non-secret actor attestation.
        # A caller-supplied role string or owner_confirmation reference is not proof.
        self.actor_verifier = actor_verifier

    def records(self) -> list[dict]:
        if not self.path.exists():
            return []
        return [json.loads(l) for l in self.path.read_text(encoding="utf-8").splitlines() if l.strip()]

    def draft(self, actor: str, action: str, *, audit_id: str, commit: str | None = None, package_sha256: str | None = None,
              verdict: str | None = None, open_findings: list | None = None, owner_confirmation: str | None = None,
              data: dict | None = None, at_utc: str | None = None) -> dict:
        """The exact record body that the next append() will store (without proof and hash): sign this."""
        recs = self.records()
        return {"seq": len(recs) + 1, "prev_hash": recs[-1]["record_hash"] if recs else GENESIS, "actor": actor,
                "action": action, "audit_id": audit_id, "commit": commit, "package_sha256": package_sha256,
                "verdict": verdict, "open_findings": open_findings or [], "owner_confirmation": owner_confirmation,
                "at_utc": at_utc or dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "data": data or {}}

    def append(self, actor: str, action: str, *, audit_id: str, commit: str | None = None, package_sha256: str | None = None,
               verdict: str | None = None, open_findings: list | None = None, owner_confirmation: str | None = None,
               data: dict | None = None, at_utc: str | None = None, actor_proof=None) -> dict:
        if actor not in ACTORS or action not in ACTORS[actor]:
            raise PermissionError(f"actor {actor} may not perform {action}")
        if self.actor_verifier is None:
            raise PermissionError("actor identity is unverified: configure a trusted actor_verifier")
        draft = self.draft(actor, action, audit_id=audit_id, commit=commit, package_sha256=package_sha256, verdict=verdict,
                           open_findings=open_findings, owner_confirmation=owner_confirmation, data=data, at_utc=at_utc)
        try:
            if getattr(self.actor_verifier, "cryptographic", False):
                # R1.3: Ed25519 signature over this exact record, its position (seq, prev_hash) and package identity.
                authenticated, why = self.actor_verifier.verify_record(draft, actor_proof)
            else:  # 1.2.1 callable adapter (non-cryptographic; refused for baseline promotion)
                authenticated, why = self.actor_verifier(actor, action, actor_proof, owner_confirmation), "callable verifier"
        except Exception as e:
            raise PermissionError(f"actor identity verification failed: {type(e).__name__}") from e
        if authenticated is not True:
            raise PermissionError(f"actor identity/proof was not authenticated ({why})")
        if actor == "AUDITOR" and not owner_confirmation:
            raise PermissionError("an auditor verdict is recorded only with the owner's relay reference")
        if actor == "AUDITOR" and not (package_sha256 and audit_id):
            raise PermissionError("an auditor verdict must name the audit id and the package SHA-256")
        if action == "baseline_promoted" and not owner_confirmation:
            raise PermissionError("baseline promotion needs an owner confirmation reference")
        chk = self.verify()
        if chk["status"] != "PASS":
            raise ValueError(f"history chain broken, refusing to append: {chk['errors']}")
        if self.records() and draft["prev_hash"] != self.records()[-1]["record_hash"]:
            raise ValueError("history changed while the record was being signed")
        rec = {**draft, "actor_proof": actor_proof, "identity_verified": True}
        rec["record_hash"] = sha256_bytes(canonical_json(rec))
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
        return rec

    def verify(self, expected_head_hash: str | None = None) -> dict:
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
                computed = sha256_bytes(canonical_json(body))
            except (TypeError, ValueError, RecursionError):  # non-finite numbers etc. (owner's 1.2.1): BROKEN, not a crash
                computed = None
                errors.append(f"record {k}: content is not canonical JSON")
            if computed != r.get("record_hash"):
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
                    if getattr(self.actor_verifier, "cryptographic", False):
                        okv, _why = self.actor_verifier.verify_record(r, r.get("actor_proof"))
                    else:
                        okv = self.actor_verifier(r.get("actor"), r.get("action"), r.get("actor_proof"), r.get("owner_confirmation"))
                except Exception:
                    okv = False
                if okv is not True:
                    errors.append(f"record {k}: actor proof failed external re-verification")
            prev = r.get("record_hash")
        if expected_head_hash is not None:
            if not isinstance(expected_head_hash, str) or not _SHA_RE.fullmatch(expected_head_hash):
                errors.append("external history head anchor is malformed")
            elif prev != expected_head_hash:
                errors.append("history head does not match the out-of-band anchor")
        return {"status": "PASS" if not errors else "BROKEN", "errors": errors, "length": len(recs),
                "head": prev}


# ---------------------------------------------------------------- escalation and gates
SECURITY_PATHS = re.compile(r"(scan|secret|exclude|credential|integrity|verify|recovery|permission|fmae_)", re.I)


def required_mode(requested: str, *, baseline: dict, changes: list[dict], deltas_since_deep: int = 0,
                  touches_owner_decisions: bool = False, fits_parts: bool = True, release_event: bool = False,
                  accepted_risks: set | None = None) -> dict:
    """changes: [{"path", "lines"}]. accepted_risks = owner_tokens(...)["waivers"] (verified), never a bare state.
    Returns {"mode", "reasons"} — never lower than requested."""
    order = ["DELTA", "DEEP", "RELEASE"]
    reasons = []
    if release_event:
        reasons.append("release event (merge/deploy/publish/READY)")
    if baseline.get("verdict") != "PASS":
        reasons.append(f"baseline verdict {baseline.get('verdict')}")
    waived = set(accepted_risks or ())
    if any(f["severity"] in ("P0", "P1") and f["state"] != "VERIFIED_CLOSED"
           and not (f["state"] in ("ACCEPTED_RISK", "WONT_FIX") and f["id"] in waived and f["severity"] != "P0")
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


def _canonical_scope_path(root: Path, raw: str) -> tuple[str, Path]:
    """Resolve a canonical relative scope path without following symlinks."""
    if not isinstance(raw, str) or not raw or "\x00" in raw or "\\" in raw:
        raise ValueError(f"invalid scope path: {raw!r}")
    pp = PurePosixPath(raw)
    if pp.is_absolute() or any(part in ("..", "") for part in pp.parts):
        raise ValueError(f"unsafe scope path: {raw!r}")
    norm = pp.as_posix()
    if raw not in (".", norm):
        raise ValueError(f"non-canonical scope path: {raw!r}")
    cur = root
    for part in pp.parts:
        cur = cur / part
        try:
            cur.lstat()
        except OSError as exc:
            raise ValueError(f"scope path missing: {raw!r}: {exc}") from exc
        if cur.is_symlink() or not cur.resolve(strict=True).is_relative_to(root):
            raise ValueError(f"symlink / path escape in scope: {raw!r}")
    return norm, cur


def _scope_files(root: Path, scopes: list[str]) -> set[str]:
    """Enumerate every regular file in scope; reject symlinks and special files."""
    found: set[str] = set()
    for raw in scopes:
        _, target = _canonical_scope_path(root, raw)
        if target.is_file():
            found.add(target.relative_to(root).as_posix())
            continue
        if not target.is_dir():
            raise ValueError(f"scope entry is not a regular file or directory: {raw}")
        for base, dirs, files in os.walk(target, topdown=True, followlinks=False):
            basep = Path(base)
            if basep == root and ".git" in dirs:
                dirs.remove(".git")
            for name in list(dirs):
                p = basep / name
                if p.is_symlink() or not p.is_dir():
                    raise ValueError(f"symlink or non-directory entry in scope: {p.relative_to(root)}")
            for name in files:
                p = basep / name
                rel = p.relative_to(root).as_posix()
                if p.is_symlink() or not p.is_file():
                    raise ValueError(f"symlink or non-regular file in scope: {rel}")
                found.add(rel)
    return found


def _inside_scopes(path: str, scopes: list[str]) -> bool:
    p = PurePosixPath(path)
    for raw in scopes:
        s = PurePosixPath(raw)
        if raw == "." or p == s or s in p.parents:
            return True
    return False


def check_deep_complete(package: dict, root) -> dict:
    """DEEP completeness against an exact, clean Git checkout and canonical filesystem scope."""
    root = Path(root).resolve(strict=True)
    missing, mismatch = [], []
    inputs = package.get("inputs") if isinstance(package.get("inputs"), dict) else {}
    for key, typ in (("changes", list), ("full_sources", dict), ("checksums", dict)):
        if not isinstance(package.get(key), typ):
            missing.append(f"{key} ({typ.__name__}) missing or malformed")
    if not inputs:
        missing.append("input list (scope hashes)")
    scopes = package.get("scope")
    if not isinstance(scopes, list) or not scopes:
        missing.append("non-empty scope list")
        scopes = []
    norm_scopes = []
    try:
        for raw in scopes:
            norm, _ = _canonical_scope_path(root, raw)
            norm_scopes.append(norm)
        if len(set(norm_scopes)) != len(norm_scopes):
            missing.append("duplicate scope entries")
    except (OSError, ValueError) as exc:
        missing.append(f"unsafe or invalid scope: {exc}")
        norm_scopes = []

    new_commit, base_commit = package.get("new_commit"), package.get("base_commit")
    if not isinstance(new_commit, str) or not _COMMIT_RE.fullmatch(new_commit):
        missing.append("new_commit missing or malformed")
    if not isinstance(base_commit, str) or not _COMMIT_RE.fullmatch(base_commit):
        missing.append("base_commit missing or malformed")
    try:
        top = Path(_git(root, "rev-parse", "--show-toplevel").strip()).resolve(strict=True)
        head = _git(root, "rev-parse", "HEAD").strip()
        if top != root:
            missing.append("root is not the Git checkout root")
        if head != new_commit:
            mismatch.append(f"checkout HEAD {head} != package new_commit {new_commit}")
        _git(root, "cat-file", "-e", f"{base_commit}^{{commit}}")
        _git(root, "cat-file", "-e", f"{new_commit}^{{commit}}")
        dirty = _git(root, "status", "--porcelain=v1", "--untracked-files=all", "--", *norm_scopes)
        if dirty:
            mismatch.append("Git checkout has modified, staged or untracked files in scope")
        actual_diff = _git(root, "diff", "--no-ext-diff", "--no-color", base_commit, new_commit, "--", *norm_scopes)
        supplied_diff = package.get("diff")
        if not isinstance(supplied_diff, str) or supplied_diff.strip() != actual_diff.strip() or not actual_diff.strip():
            mismatch.append("supplied diff is not the exact Git diff for base_commit..new_commit and scope")
        raw_names = _git(root, "diff", "--name-status", "--no-renames", base_commit, new_commit, "--", *norm_scopes)
        actual_changes = {}
        for line in raw_names.splitlines():
            fields = line.split("\t", 1)
            if len(fields) == 2 and fields[0] in ("A", "M", "D"):
                actual_changes[fields[1]] = fields[0]
            else:
                mismatch.append(f"unparseable Git change record: {line[:120]}")
        supplied_changes = {}
        for c in package.get("changes") if isinstance(package.get("changes"), list) else []:
            if not isinstance(c, dict) or not isinstance(c.get("path"), str) or c.get("status") not in ("A", "M", "D"):
                missing.append("malformed change record"); continue
            p = c["path"]
            if p in supplied_changes:
                mismatch.append(f"duplicate change record: {p}")
            supplied_changes[p] = c["status"]
            if not _inside_scopes(p, norm_scopes):
                missing.append(f"changed path outside declared scope: {p}")
        if supplied_changes != actual_changes:
            mismatch.append("changes list does not exactly match Git name-status diff")
    except (subprocess.CalledProcessError, OSError, ValueError) as exc:
        missing.append(f"Git checkout/diff verification failed: {exc}")

    bad_hex = [p for p, h in list(inputs.items()) + list((package.get("checksums") or {}).items())
               if not (isinstance(h, str) and re.fullmatch(r"[0-9a-f]{64}", h))]
    if bad_hex:
        mismatch.append(f"not a SHA-256 value for {sorted(set(bad_hex))[:3]}")
    for path, h in inputs.items():
        try:
            _, fp = _canonical_scope_path(root, path)
        except (OSError, ValueError) as exc:
            missing.append(f"unsafe input path {path!r}: {exc}")
            continue
        if not _inside_scopes(path, norm_scopes):
            missing.append(f"input outside declared scope: {path}")
            continue
        if not fp.is_file():
            missing.append(f"scope file {path} not present"); continue
        if sha256_bytes(fp.read_bytes()) != h:
            mismatch.append(f"recorded hash of {path} is not the real content hash")
    if norm_scopes:
        try:
            real = _scope_files(root, norm_scopes)
            unlisted = sorted(real - set(inputs))
            extra = sorted(set(inputs) - real)
            if unlisted:
                missing.append(f"incomplete input coverage: {len(unlisted)} files in scope not listed, e.g. {unlisted[:3]}")
            if extra:
                missing.append(f"input list contains files not present in scope: {extra[:3]}")
        except (OSError, ValueError) as exc:
            missing.append(f"scope enumeration failed: {exc}")
    for c in package.get("changes") if isinstance(package.get("changes"), list) else []:
        if not isinstance(c, dict) or not isinstance(c.get("path"), str) or not c["path"]:
            continue
        p = c["path"]
        if c.get("status") != "D":
            ck = (package.get("checksums") or {}).get(p)
            try:
                _, fp = _canonical_scope_path(root, p)
                real_h = sha256_bytes(fp.read_bytes()) if fp.is_file() else None
            except (OSError, ValueError) as exc:
                real_h = None
                missing.append(f"unsafe changed path {p}: {exc}")
            if p not in inputs:
                missing.append(f"changed file {p} not in input list")
            if ck is None:
                missing.append(f"checksum of {p}")
            elif ck != real_h:
                mismatch.append(f"checksum of {p} does not match the file (fabricated or stale)")
            if c.get("critical"):
                src = (package.get("full_sources") or {}).get(p)
                if src is None:
                    missing.append(f"full source of {p}")
                elif real_h is None or sha256_bytes(src.encode("utf-8")) != real_h:
                    mismatch.append(f"full source of {p} is not the real file content")
    ev = check_evidence_fresh(package, package.get("evidence") or [])
    if ev["status"] != "FRESH":
        missing.append(f"evidence {ev['status']}: " + "; ".join(w for i in ev["items"] for w in i["why"])[:400])
    status = "COMPLETE" if not (missing or mismatch) else "INCOMPLETE"
    return {"status": status, "missing": missing, "mismatch": mismatch, "evidence": ev}

MSG_ID = re.compile(r"cmsg_[A-Za-z0-9]{10,}")


def owner_tokens(history: "History", audit_id: str, package_sha256: str) -> dict:
    """Owner acceptances that are bound to THIS package. An OWNER record counts only if the chain is intact,
    it carries a chat message reference (cmsg_...) and data.quote contains the owner's words with a token:
      ACCEPT <AUDIT_ID> <full 64-hex package SHA-256>              -> accept a PASS baseline
      ACCEPT-CONDITIONAL <AUDIT_ID> <full SHA-256>                  -> accept a CONDITIONAL baseline
      WAIVER <FINDING_ID> <AUDIT_ID> <full SHA-256>                 -> accept one open finding as a risk
    The message reference lets a human check the quote in the chat (see F-R11-02)."""
    out = {"chain": history.verify()["status"], "accept": False, "accept_conditional": False, "waivers": set()}
    if out["chain"] != "PASS" or not package_sha256:
        return out
    if not isinstance(package_sha256, str) or not _SHA_RE.fullmatch(package_sha256):
        return out
    sha_full = re.escape(package_sha256); aid = re.escape(audit_id)
    for r in history.records():
        if r.get("actor") != "OWNER" or not MSG_ID.fullmatch(str(r.get("owner_confirmation") or "")):
            continue
        q = str((r.get("data") or {}).get("quote", ""))
        if r["action"] in ("decision", "baseline_promoted"):
            out["accept"] |= bool(re.search(rf"(?<![\w-])ACCEPT {aid} {sha_full}\b", q))
            out["accept_conditional"] |= bool(re.search(rf"(?<![\w-])ACCEPT-CONDITIONAL {aid} {sha_full}\b", q))
        if r["action"] == "risk_accepted":
            out["waivers"] |= {m.group(1) for m in re.finditer(rf"\bWAIVER ([A-Za-z0-9_.\-]+) {aid} {sha_full}\b", q)}
    return out


def can_promote_baseline(history: "History", audit_id: str, package_sha256: str, findings: list[dict], *,
                         expected_history_head_hash: str | None = None) -> dict:
    """Eligibility only. A baseline may be promoted only if: the history chain is intact AND every record's actor
    proof re-verifies through the history's trusted actor_verifier (1.2.1; no verifier -> blocked); the latest AUDITOR verdict for this
    audit id AND this package hash is PASS or CONDITIONAL; the owner accepted exactly that verdict for exactly
    this package (ACCEPT / ACCEPT-CONDITIONAL token); no P0 is open (P0 cannot be waived); every other open
    finding (incl. ACCEPTED_RISK / WONT_FIX) has a verifiable owner WAIVER for this package."""
    why = []
    if not getattr(history.actor_verifier, "cryptographic", False):
        return {"allowed": False, "eligible": False,
                "why": ["history actor verifier is not cryptographic (Ed25519 keyring required)"]}
    if expected_history_head_hash is None:
        return {"allowed": False, "eligible": False, "why": ["out-of-band history head anchor is required"]}
    chk = history.verify(expected_history_head_hash)
    if chk["status"] != "PASS":
        return {"allowed": False, "eligible": False, "why": [f"history chain / anchor {chk['status']}: {chk['errors']}"]}
    verdicts = [r for r in history.records() if r.get("actor") == "AUDITOR" and r.get("action") == "verdict"
                and r.get("audit_id") == audit_id and r.get("package_sha256") == package_sha256]
    verdict = verdicts[-1]["verdict"] if verdicts else None
    if verdict not in ("PASS", "CONDITIONAL"):
        why.append(f"auditor verdict for this package: {verdict}")
    tok = owner_tokens(history, audit_id, package_sha256)
    if verdict == "PASS" and not tok["accept"]:
        why.append(f"no owner acceptance 'ACCEPT {audit_id} {package_sha256}'")
    if verdict == "CONDITIONAL" and not tok["accept_conditional"]:
        why.append(f"CONDITIONAL needs explicit owner acceptance 'ACCEPT-CONDITIONAL {audit_id} {package_sha256}'")
    for f in findings:
        if f.get("state") == "VERIFIED_CLOSED":
            continue
        if f.get("severity") == "P0":
            why.append(f"open P0 {f['id']} (cannot be waived)")
        elif f["id"] not in tok["waivers"]:
            why.append(f"open {f.get('severity')} {f['id']} ({f.get('state')}) without owner WAIVER for this package")
    eligible = not why
    if eligible and not BASELINE_PROMOTION_AUTHORIZED:
        why.append("baseline promotion is not authorized: the Ed25519 verifier still awaits independent audit and the "
                   "owner's decision (BASELINE_PROMOTION_AUTHORIZED = False)")
    return {"allowed": eligible and BASELINE_PROMOTION_AUTHORIZED, "eligible": eligible, "why": why, "verdict": verdict,
            "owner_tokens": {**tok, "waivers": sorted(tok["waivers"])}}
