"""Transport-independent authenticated worker protocol and deterministic local simulator.

No network listener, remote upload, code execution, provider activation, or secret provisioning.
Production use requires durable replay state and managed secret storage.
"""
from __future__ import annotations
import base64, hashlib, hmac, json, re, threading, time
from dataclasses import dataclass
from typing import Callable

_NONCE_RE = re.compile(r"^[0-9a-f]{32}$")
_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
_MAX_BODY_BYTES = 1_048_576

class ProtocolError(ValueError):
    """A request failed protocol validation."""

@dataclass(frozen=True)
class SignedRequest:
    worker_id: str
    request_id: str
    method: str
    path: str
    timestamp: int
    nonce: str
    body: bytes
    signature: str

@dataclass(frozen=True)
class WorkerResult:
    request_id: str
    status: str
    result: dict[str, object]

def _canonical_bytes(request: SignedRequest) -> bytes:
    fields = (
        request.worker_id.encode("utf-8"), request.request_id.encode("utf-8"),
        request.method.upper().encode("ascii"), request.path.encode("utf-8"),
        str(request.timestamp).encode("ascii"), request.nonce.encode("ascii"), request.body,
    )
    return b"".join(len(field).to_bytes(8, "big") + field for field in fields)

def sign_request(*, worker_id: str, request_id: str, secret: bytes, body: bytes,
                 timestamp: int | None = None, nonce: str | None = None,
                 method: str = "POST", path: str = "/v1/execute") -> SignedRequest:
    """Create an HMAC-SHA256 signed request; secret is supplied by the caller."""
    if len(secret) < 32:
        raise ProtocolError("worker secret must contain at least 32 bytes")
    request = SignedRequest(
        worker_id, request_id, method.upper(), path,
        int(time.time()) if timestamp is None else int(timestamp),
        nonce or __import__("secrets").token_hex(16), bytes(body), "",
    )
    signature = hmac.new(secret, _canonical_bytes(request), hashlib.sha256).hexdigest()
    return SignedRequest(**{**request.__dict__, "signature": signature})

class HMACRequestVerifier:
    """Verify worker identity, message integrity, clock skew and one-time nonces."""
    def __init__(self, secrets_by_worker: dict[str, bytes], *, max_clock_skew_seconds: int = 60,
                 max_body_bytes: int = _MAX_BODY_BYTES, nonce_ttl_seconds: int = 120,
                 clock: Callable[[], float] = time.time):
        if max_clock_skew_seconds < 0 or max_body_bytes < 1 or nonce_ttl_seconds < 1:
            raise ValueError("protocol limits must be positive")
        if not secrets_by_worker or any(len(secret) < 32 for secret in secrets_by_worker.values()):
            raise ValueError("each registered worker needs a secret of at least 32 bytes")
        self._secrets = dict(secrets_by_worker)
        self._max_skew, self._max_body, self._nonce_ttl = max_clock_skew_seconds, max_body_bytes, nonce_ttl_seconds
        self._clock = clock
        self._seen: dict[tuple[str, str], float] = {}
        self._lock = threading.Lock()

    def verify(self, request: SignedRequest) -> None:
        if request.method != "POST" or request.path != "/v1/execute":
            raise ProtocolError("unsupported method or endpoint")
        if not request.worker_id or request.worker_id not in self._secrets:
            raise ProtocolError("unknown worker identity")
        if not _REQUEST_ID_RE.fullmatch(request.request_id):
            raise ProtocolError("invalid request id")
        if not _NONCE_RE.fullmatch(request.nonce):
            raise ProtocolError("invalid nonce")
        if len(request.body) > self._max_body:
            raise ProtocolError("request body exceeds configured limit")
        now = self._clock()
        if abs(now - request.timestamp) > self._max_skew:
            raise ProtocolError("request timestamp outside allowed clock skew")
        expected = hmac.new(self._secrets[request.worker_id], _canonical_bytes(request), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, request.signature):
            raise ProtocolError("request signature is invalid")
        key = (request.worker_id, request.nonce)
        with self._lock:
            for item, seen_at in list(self._seen.items()):
                if now - seen_at > self._nonce_ttl:
                    del self._seen[item]
            if key in self._seen:
                raise ProtocolError("replayed nonce")
            self._seen[key] = now

class LocalWorkerSimulator:
    """Deterministic local-only worker; accepts a tiny allow-listed operation set."""
    def __init__(self, verifier: HMACRequestVerifier):
        self._verifier = verifier
        self._completed: dict[tuple[str, str], tuple[str, WorkerResult]] = {}
        self._lock = threading.Lock()

    def handle(self, request: SignedRequest) -> WorkerResult:
        self._verifier.verify(request)
        key = (request.worker_id, request.request_id)
        body_digest = hashlib.sha256(request.body).hexdigest()
        with self._lock:
            previous = self._completed.get(key)
            if previous is not None:
                previous_digest, previous_result = previous
                if previous_digest != body_digest:
                    raise ProtocolError("request id reused with a different payload")
                return previous_result
        try:
            payload = json.loads(request.body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ProtocolError("body must be valid UTF-8 JSON") from exc
        if not isinstance(payload, dict) or set(payload) != {"operation", "input_b64"}:
            raise ProtocolError("payload schema mismatch")
        if payload["operation"] != "sha256":
            raise ProtocolError("operation is not allow-listed")
        if not isinstance(payload["input_b64"], str):
            raise ProtocolError("input_b64 must be a string")
        try:
            raw = base64.b64decode(payload["input_b64"], validate=True)
        except (ValueError, base64.binascii.Error) as exc:
            raise ProtocolError("input_b64 is malformed") from exc
        if len(raw) > self._verifier._max_body:
            raise ProtocolError("decoded input exceeds configured limit")
        result = WorkerResult(request.request_id, "completed", {
            "sha256": hashlib.sha256(raw).hexdigest(), "size_bytes": len(raw),
        })
        with self._lock:
            previous = self._completed.setdefault(key, (body_digest, result))
            if previous[0] != body_digest:
                raise ProtocolError("request id reused with a different payload")
            result = previous[1]
        return result
