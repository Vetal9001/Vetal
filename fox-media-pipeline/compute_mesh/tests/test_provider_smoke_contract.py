"""Offline contract tests for the one-shot provider smoke runner."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import unittest


SCRIPT = Path(__file__).resolve().parents[3] / ".github" / "scripts" / "fox_provider_smoke.py"
SPEC = importlib.util.spec_from_file_location("fox_provider_smoke", SCRIPT)
assert SPEC and SPEC.loader
smoke = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(smoke)


class ProviderSmokeContractTests(unittest.TestCase):
    def valid_attestation(self):
        return {
            "status": "PASS",
            "device": "cuda:0",
            "cuda_available": True,
            "gpu_name": "NVIDIA Test GPU",
            "gpu_runtime_ms": 12.5,
            "checksum": 123.456,
            "challenge": smoke.EXPECTED,
        }

    def test_hf_requires_cuda_and_device_attestation(self):
        gpu, elapsed = smoke.validate_hf_attestation(self.valid_attestation())
        self.assertEqual(gpu, "NVIDIA Test GPU")
        self.assertEqual(elapsed, 12.5)

    def test_hf_sanitizes_provider_supplied_gpu_name(self):
        payload = self.valid_attestation()
        payload["gpu_name"] = "NVIDIA\n[spoof](https://example.invalid)"
        gpu, _ = smoke.validate_hf_attestation(payload)
        self.assertNotIn("\\n", gpu)
        self.assertNotIn("[", gpu)
        self.assertNotIn("]", gpu)

    def test_hf_rejects_cpu_execution(self):
        payload = self.valid_attestation()
        payload["device"] = "cpu"
        with self.assertRaisesRegex(smoke.SmokeError, "attestation_failed"):
            smoke.validate_hf_attestation(payload)

    def test_hf_rejects_missing_gpu_name(self):
        payload = self.valid_attestation()
        payload["gpu_name"] = ""
        with self.assertRaises(smoke.SmokeError):
            smoke.validate_hf_attestation(payload)

    def test_hf_rejects_runtime_over_quota_cap(self):
        payload = self.valid_attestation()
        payload["gpu_runtime_ms"] = 20_001
        with self.assertRaises(smoke.SmokeError):
            smoke.validate_hf_attestation(payload)

    def test_hf_rejects_wrong_challenge_and_missing_checksum(self):
        payload = self.valid_attestation()
        payload["challenge"] = "wrong"
        with self.assertRaises(smoke.SmokeError):
            smoke.validate_hf_attestation(payload)
        payload = self.valid_attestation()
        payload.pop("checksum")
        with self.assertRaises(smoke.SmokeError):
            smoke.validate_hf_attestation(payload)

    def test_hf_sse_parser_reads_complete_event_payload(self):
        stream = 'event: complete\ndata: [{"status":"PASS","device":"cuda"}]\n'
        self.assertEqual(smoke._complete_payload(stream), [{"status": "PASS", "device": "cuda"}])

    def test_hf_sse_parser_rejects_missing_complete_event(self):
        with self.assertRaisesRegex(smoke.SmokeError, "payload_missing"):
            smoke._complete_payload("event: generating\ndata: []\n")


if __name__ == "__main__":
    unittest.main()
