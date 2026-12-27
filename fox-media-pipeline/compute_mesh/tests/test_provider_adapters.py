import unittest

from compute_mesh.provider_adapters import (
    AdapterBlocked, CloudflareWorkersAIAdapter, HuggingFaceZeroGPUAdapter, LiveApproval,
)


APPROVED = LiveApproval(
    enabled=True, owner_approved=True, terms_reviewed=True, free_tier_verified=True,
    no_payment_method_verified=True, no_overage_verified=True,
)


class ProviderAdapterTests(unittest.TestCase):
    def test_cloudflare_default_is_disabled_and_never_calls_transport(self):
        calls = []
        adapter = CloudflareWorkersAIAdapter(
            account_id="a" * 32, model_id="@cf/example/model",
            free_model_allowlist=("@cf/example/model",), transport=lambda *a: calls.append(a),
        )
        with self.assertRaisesRegex(AdapterBlocked, "disabled"):
            adapter.infer("synthetic test", "not-a-real-token")
        self.assertEqual(calls, [])

    def test_cloudflare_requires_explicit_free_model_allowlist(self):
        adapter = CloudflareWorkersAIAdapter(
            account_id="a" * 32, model_id="@cf/example/model",
            free_model_allowlist=(), approval=APPROVED, transport=lambda *a: {},
        )
        with self.assertRaisesRegex(AdapterBlocked, "allowlist"):
            adapter.infer("synthetic test", "secret")

    def test_cloudflare_one_request_circuit_breaker(self):
        calls = []
        adapter = CloudflareWorkersAIAdapter(
            account_id="a" * 32, model_id="@cf/example/model",
            free_model_allowlist=("@cf/example/model",), approval=APPROVED,
            transport=lambda *a: calls.append(a) or {"success": True},
        )
        result = adapter.infer("synthetic public text", "credential")
        self.assertEqual(result.status, "RESPONSE_RECEIVED")
        self.assertEqual(len(calls), 1)
        with self.assertRaisesRegex(AdapterBlocked, "circuit breaker"):
            adapter.infer("second request", "credential")
        self.assertEqual(len(calls), 1)
        self.assertIn("/ai/run/@cf/example/model", calls[0][0])

    def test_cloudflare_rejects_bad_account_and_missing_token(self):
        for account, token in (("bad", "x"), ("a" * 32, None)):
            adapter = CloudflareWorkersAIAdapter(
                account_id=account, model_id="m", free_model_allowlist=("m",),
                approval=APPROVED, transport=lambda *a: {},
            )
            with self.assertRaises(AdapterBlocked):
                adapter.infer("synthetic", token)

    def test_huggingface_requires_explicit_space_api_and_injected_invoker(self):
        calls = []
        adapter = HuggingFaceZeroGPUAdapter(
            space="owner/space", api_name="/predict", approval=APPROVED,
            invoker=lambda *a: calls.append(a) or "ok",
        )
        self.assertEqual(adapter.infer("synthetic").payload, "ok")
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][:3], ("owner/space", "/predict", "synthetic"))
        with self.assertRaisesRegex(AdapterBlocked, "circuit breaker"):
            adapter.infer("again")

    def test_huggingface_rejects_unknown_api_contract(self):
        adapter = HuggingFaceZeroGPUAdapter(
            space="owner/space", api_name="", approval=APPROVED, invoker=lambda *a: "no",
        )
        with self.assertRaisesRegex(AdapterBlocked, "api_name"):
            adapter.infer("synthetic")

    def test_all_adapters_reject_private_or_oversized_input(self):
        adapter = HuggingFaceZeroGPUAdapter(
            space="owner/space", api_name="/predict", approval=APPROVED, invoker=lambda *a: "ok",
        )
        with self.assertRaisesRegex(AdapterBlocked, "credential"):
            adapter.infer("api_key=should-not-be-here")
        with self.assertRaisesRegex(AdapterBlocked, "2000"):
            adapter.infer("x" * 2001)

    def test_request_ceiling_cannot_be_raised(self):
        approval = LiveApproval(
            enabled=True, owner_approved=True, terms_reviewed=True, free_tier_verified=True,
            no_payment_method_verified=True, no_overage_verified=True, max_requests=2,
        )
        adapter = HuggingFaceZeroGPUAdapter(
            space="owner/space", api_name="/predict", approval=approval, invoker=lambda *a: "ok",
        )
        with self.assertRaisesRegex(AdapterBlocked, "exactly one"):
            adapter.infer("synthetic")


if __name__ == "__main__":
    unittest.main()
