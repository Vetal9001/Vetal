"""Adversarial tests for authenticated ROBOCOP worker protocol."""
import base64, hashlib, json, unittest
from compute_mesh.worker_protocol import HMACRequestVerifier, LocalWorkerSimulator, ProtocolError, sign_request

class WorkerProtocolTests(unittest.TestCase):
    def setUp(self):
        self.secret, self.now = b"x" * 32, 1_700_000_000
        self.verifier = HMACRequestVerifier({"worker-a": self.secret},
            max_clock_skew_seconds=30, max_body_bytes=1024, clock=lambda: self.now)
        self.worker = LocalWorkerSimulator(self.verifier)

    def request(self, *, request_id="job-1", nonce="a" * 32, body=None, timestamp=None, **kwargs):
        if body is None:
            body = json.dumps({"operation":"sha256",
                "input_b64":base64.b64encode(b"hello").decode("ascii")}).encode()
        return sign_request(worker_id="worker-a", request_id=request_id, secret=self.secret,
            body=body, timestamp=self.now if timestamp is None else timestamp, nonce=nonce, **kwargs)

    def test_signed_request_executes_allowlisted_operation(self):
        result = self.worker.handle(self.request())
        self.assertEqual(result.status, "completed")
        self.assertEqual(result.result["sha256"], hashlib.sha256(b"hello").hexdigest())
        self.assertEqual(result.result["size_bytes"], 5)

    def test_replayed_nonce_is_rejected(self):
        request = self.request()
        self.worker.handle(request)
        with self.assertRaisesRegex(ProtocolError, "replayed nonce"): self.worker.handle(request)

    def test_tampered_body_is_rejected(self):
        request = self.request()
        tampered = type(request)(**{**request.__dict__, "body": b'{"operation":"evil"}'})
        with self.assertRaisesRegex(ProtocolError, "signature"): self.worker.handle(tampered)

    def test_unknown_worker_is_rejected(self):
        request = sign_request(worker_id="unknown", request_id="job-2", secret=self.secret,
            body=b"{}", timestamp=self.now, nonce="b" * 32)
        with self.assertRaisesRegex(ProtocolError, "unknown worker"): self.worker.handle(request)

    def test_stale_timestamp_is_rejected(self):
        request = self.request(timestamp=self.now - 31, nonce="c" * 32)
        with self.assertRaisesRegex(ProtocolError, "clock skew"): self.worker.handle(request)

    def test_wrong_method_and_path_are_rejected(self):
        for kwargs in ({"method":"GET"}, {"path":"/admin"}):
            with self.subTest(kwargs=kwargs):
                with self.assertRaisesRegex(ProtocolError, "unsupported"):
                    self.worker.handle(self.request(nonce="d" * 32, **kwargs))

    def test_unlisted_operation_and_extra_fields_are_rejected(self):
        for payload in ({"operation":"shell","input_b64":""},
                        {"operation":"sha256","input_b64":"","command":"id"}):
            with self.subTest(payload=payload):
                with self.assertRaises(ProtocolError):
                    self.worker.handle(self.request(body=json.dumps(payload).encode(), nonce="e" * 32))

    def test_malformed_base64_is_rejected(self):
        body = json.dumps({"operation":"sha256","input_b64":"%%"}).encode()
        with self.assertRaisesRegex(ProtocolError, "malformed"): self.worker.handle(self.request(body=body))

    def test_request_body_limit_is_enforced(self):
        with self.assertRaisesRegex(ProtocolError, "body exceeds"):
            self.worker.handle(self.request(body=b"x" * 1025))

    def test_secret_minimum_length_is_enforced(self):
        with self.assertRaisesRegex(ProtocolError, "32 bytes"):
            sign_request(worker_id="worker-a", request_id="job", secret=b"short", body=b"{}")

    def test_same_request_id_is_idempotent_with_fresh_nonce(self):
        first = self.worker.handle(self.request(nonce="f" * 32))
        second = self.worker.handle(self.request(nonce="0" * 32))
        self.assertEqual(first, second)

    def test_request_id_cannot_be_reused_with_different_payload(self):
        self.worker.handle(self.request(nonce="1" * 32))
        different = json.dumps({"operation":"sha256",
            "input_b64":base64.b64encode(b"changed").decode("ascii")}).encode()
        with self.assertRaisesRegex(ProtocolError, "different payload"):
            self.worker.handle(self.request(body=different, nonce="2" * 32))

    def test_nonce_expires_after_ttl(self):
        request = self.request()
        self.worker.handle(request)
        self.now += 121
        refreshed = self.request(nonce=request.nonce, timestamp=self.now)
        self.worker.handle(refreshed)

if __name__ == "__main__": unittest.main()
