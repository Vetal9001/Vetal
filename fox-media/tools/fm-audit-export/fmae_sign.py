"""FM-AUDIT-EXPORT / FOX DELTA prototype — cryptographic actor verification for the audit history.

Ed25519 (RFC 8032) in pure Python standard library, so it costs nothing and needs no package or service.
The arithmetic follows the reference code of RFC 8032 section 6 and is checked against the RFC test vectors
(tests/test_lab.py). Verification is what the tool does; signing is offered for the owner and auditor to
use on their own machine. Signing here is NOT constant-time: do not sign on a shared or untrusted machine.

What is signed (see THREAT_MODEL_ACTOR_VERIFIER.md):
  DOMAIN + canonical JSON of the history record without record_hash / actor_proof / identity_verified,
  plus the key id. The record already contains seq, prev_hash (previous history hash), actor, action,
  audit_id, package_sha256 (package identity), commit, verdict, open_findings, owner_confirmation, at_utc
  and data. So a signature cannot be moved to another position, history, package or text.

No keys are stored in the repository. A keyring (public keys only) is loaded from a file the owner keeps;
private keys never leave the signer's machine.

CLI (owner / auditor, on their own machine):
  python3 fmae_sign.py keygen  KEYFILE              # writes a private seed (hex) with mode 0600, prints the public key
  python3 fmae_sign.py pubkey  KEYFILE
  python3 fmae_sign.py sign    KEYFILE PAYLOADFILE  # prints the signature (hex) of the payload bytes
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys

DOMAIN = b"FOX-DELTA-HISTORY-SIG-v1\n"
HEX64 = re.compile(r"[0-9a-f]{64}")
HEX128 = re.compile(r"[0-9a-f]{128}")
KEY_ID = re.compile(r"[A-Za-z0-9_.\-]{3,64}")

# ---------------------------------------------------------------- Ed25519 (RFC 8032, section 6)
_p = 2 ** 255 - 19
_q = 2 ** 252 + 27742317777372353535851937790883648493


def _inv(x: int) -> int:
    return pow(x, _p - 2, _p)


_d = -121665 * _inv(121666) % _p
_SQRT_M1 = pow(2, (_p - 1) // 4, _p)


def _sha512_int(b: bytes) -> int:
    return int.from_bytes(hashlib.sha512(b).digest(), "little")


def _add(P, Q):
    A, B = (P[1] - P[0]) * (Q[1] - Q[0]) % _p, (P[1] + P[0]) * (Q[1] + Q[0]) % _p
    C, D = 2 * P[3] * Q[3] * _d % _p, 2 * P[2] * Q[2] % _p
    E, F, G, H = B - A, D - C, D + C, B + A
    return (E * F % _p, G * H % _p, F * G % _p, E * H % _p)


def _mul(s: int, P):
    Q = (0, 1, 1, 0)
    while s > 0:
        if s & 1:
            Q = _add(Q, P)
        P = _add(P, P)
        s >>= 1
    return Q


def _equal(P, Q) -> bool:
    return (P[0] * Q[2] - Q[0] * P[2]) % _p == 0 and (P[1] * Q[2] - Q[1] * P[2]) % _p == 0


def _recover_x(y: int, sign: int):
    if y >= _p:
        return None
    x2 = (y * y - 1) * _inv(_d * y * y + 1)
    if x2 == 0:
        return None if sign else 0
    x = pow(x2, (_p + 3) // 8, _p)
    if (x * x - x2) % _p != 0:
        x = x * _SQRT_M1 % _p
    if (x * x - x2) % _p != 0:
        return None
    if (x & 1) != sign:
        x = _p - x
    return x


_gy = 4 * _inv(5) % _p
_gx = _recover_x(_gy, 0)
_G = (_gx, _gy, 1, _gx * _gy % _p)


def _compress(P) -> bytes:
    zinv = _inv(P[2])
    x, y = P[0] * zinv % _p, P[1] * zinv % _p
    return int.to_bytes(y | ((x & 1) << 255), 32, "little")


def _decompress(s: bytes):
    if len(s) != 32:
        return None
    y = int.from_bytes(s, "little")
    sign = y >> 255
    y &= (1 << 255) - 1
    x = _recover_x(y, sign)
    if x is None:
        return None
    return (x, y, 1, x * y % _p)


def _expand(secret: bytes):
    if len(secret) != 32:
        raise ValueError("Ed25519 secret seed must be 32 bytes")
    h = hashlib.sha512(secret).digest()
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return a, h[32:]


def public_key(secret: bytes) -> bytes:
    a, _ = _expand(secret)
    return _compress(_mul(a, _G))


def sign(secret: bytes, msg: bytes) -> bytes:
    a, prefix = _expand(secret)
    A = _compress(_mul(a, _G))
    r = _sha512_int(prefix + msg) % _q
    Rs = _compress(_mul(r, _G))
    h = _sha512_int(Rs + A + msg) % _q
    s = (r + h * a) % _q
    return Rs + int.to_bytes(s, 32, "little")


_IDENTITY = (0, 1, 1, 0)


def _is_prime_order_point(encoded: bytes) -> bool:
    """Accept only canonical, non-identity points in the prime-order Ed25519 subgroup.

    RFC-style curve decoding alone is insufficient: it also admits small-order points.
    Requiring [q]P = identity and P != identity rejects the torsion subgroup, including
    the identity-point forgery (A = R = identity, S = 0).
    """
    if not isinstance(encoded, bytes) or len(encoded) != 32:
        return False
    P = _decompress(encoded)
    if P is None or _compress(P) != encoded:
        return False
    if _equal(P, _IDENTITY):
        return False
    return _equal(_mul(_q, P), _IDENTITY)


def verify(public: bytes, msg: bytes, signature: bytes) -> bool:
    """Strict Ed25519 verification: canonical prime-subgroup points and S < q."""
    if not isinstance(public, bytes) or not isinstance(signature, bytes):
        return False
    if len(public) != 32 or len(signature) != 64:
        return False
    if not _is_prime_order_point(public):
        return False
    Rs = signature[:32]
    if not _is_prime_order_point(Rs):
        return False
    A = _decompress(public)
    R = _decompress(Rs)
    s = int.from_bytes(signature[32:], "little")
    if s >= _q:
        return False
    h = _sha512_int(Rs + public + msg) % _q
    return _equal(_mul(s, _G), _add(R, _mul(h, A)))


# ---------------------------------------------------------------- history binding
EXCLUDED = ("record_hash", "actor_proof", "identity_verified")


def _canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def signing_payload(record: dict, key_id: str) -> bytes:
    body = {k: v for k, v in record.items() if k not in EXCLUDED}
    return DOMAIN + _canonical({"key_id": key_id, "record": body})


def make_proof(secret: bytes, record: dict, key_id: str) -> dict:
    return {"alg": "ed25519", "key_id": key_id, "sig": sign(secret, signing_payload(record, key_id)).hex()}


class Ed25519Keyring:
    """Trusted public keys per actor, loaded from an owner-controlled file (never from the history itself).

    keyring JSON: {"format": "fox-delta-keyring-v1", "keys": [{"actor": "OWNER", "key_id": "owner-1",
                   "public_key": "<64 hex>", "revoked": false}]}"""
    cryptographic = True

    def __init__(self, keys: list[dict]):
        self.keys = {}
        for k in keys:
            if not (isinstance(k, dict) and k.get("actor") in ("CLAUDE", "AUDITOR", "OWNER")
                    and isinstance(k.get("key_id"), str) and KEY_ID.fullmatch(k["key_id"])
                    and isinstance(k.get("public_key"), str) and HEX64.fullmatch(k["public_key"])):
                raise ValueError(f"malformed keyring entry: {k!r}")
            if k["key_id"] in self.keys:
                raise ValueError(f"duplicate key id {k['key_id']}")
            if not _is_prime_order_point(bytes.fromhex(k["public_key"])):
                raise ValueError(f"key {k['key_id']} is not a canonical, non-identity prime-order Ed25519 point")
            self.keys[k["key_id"]] = {"actor": k["actor"], "public": bytes.fromhex(k["public_key"]),
                                      "revoked": bool(k.get("revoked", False))}
        if not self.keys:
            raise ValueError("empty keyring")

    @classmethod
    def load(cls, path) -> "Ed25519Keyring":
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
        if not isinstance(doc, dict) or doc.get("format") != "fox-delta-keyring-v1":
            raise ValueError("not a fox-delta-keyring-v1 file")
        return cls(doc.get("keys"))

    def verify_record(self, record: dict, proof) -> tuple[bool, str]:
        """Check that `proof` is a valid signature by a non-revoked key of record['actor'] over this record."""
        if not isinstance(proof, dict) or set(proof) != {"alg", "key_id", "sig"}:
            return False, "proof missing or not {alg, key_id, sig}"
        if proof["alg"] != "ed25519":
            return False, f"unsupported alg {proof['alg']!r}"
        k = self.keys.get(proof["key_id"]) if isinstance(proof["key_id"], str) else None
        if k is None:
            return False, "unknown key id"
        if k["revoked"]:
            return False, "key revoked"
        if k["actor"] != record.get("actor"):
            return False, f"key {proof['key_id']} belongs to {k['actor']}, not {record.get('actor')}"
        if not isinstance(proof["sig"], str) or not HEX128.fullmatch(proof["sig"]):
            return False, "signature is not 128 lowercase hex"
        pkg = record.get("package_sha256")
        if not (isinstance(pkg, str) and HEX64.fullmatch(pkg)):
            return False, "record does not name a package SHA-256 (package identity is part of the signed data)"
        try:
            payload = signing_payload(record, proof["key_id"])
        except (TypeError, ValueError):
            return False, "record is not canonical JSON"
        if not verify(k["public"], payload, bytes.fromhex(proof["sig"])):
            return False, "signature invalid for this record, position (seq/prev_hash) and package"
        return True, "ok"


# ---------------------------------------------------------------- CLI
def _main(argv: list[str]) -> int:
    if len(argv) >= 2 and argv[0] == "keygen":
        if os.path.exists(argv[1]):
            print("refusing to overwrite an existing key file", file=sys.stderr); return 2
        seed = os.urandom(32)
        fd = os.open(argv[1], os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(seed.hex() + "\n")
        print(public_key(seed).hex()); return 0
    if len(argv) >= 2 and argv[0] == "pubkey":
        print(public_key(bytes.fromhex(open(argv[1]).read().strip())).hex()); return 0
    if len(argv) >= 3 and argv[0] == "sign":
        seed = bytes.fromhex(open(argv[1]).read().strip())
        print(sign(seed, open(argv[2], "rb").read()).hex()); return 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
