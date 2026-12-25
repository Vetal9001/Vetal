"""Narrow, opt-in inference adapters for explicitly approved free-tier tests.

No network stack is bundled. A transport must be injected by the host, making
offline tests deterministic and preventing accidental provider calls.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable
import re


class AdapterBlocked(RuntimeError):
    """Raised when a provider request fails a local safety gate."""


@dataclass(frozen=True)
class LiveApproval:
    enabled: bool = False
    owner_approved: bool = False
    terms_reviewed: bool = False
    free_tier_verified: bool = False
    no_payment_method_verified: bool = False
    no_overage_verified: bool = False
    synthetic_public_payload_only: bool = True
    max_requests: int = 1


@dataclass(frozen=True)
class ProviderResponse:
    provider: str
    status: str
    payload: Any


Transport = Callable[[str, dict[str, str], dict[str, Any], float], Any]
GradioInvoker = Callable[[str, str, str, float], Any]


def _gate(approval: LiveApproval, counter: int) -> None:
    checks = (
        (approval.enabled, "adapter is disabled"),
        (approval.owner_approved, "explicit owner approval is missing"),
        (approval.terms_reviewed, "provider terms are not reviewed"),
        (approval.free_tier_verified, "free-tier eligibility is not verified"),
        (approval.no_payment_method_verified, "absence of payment method is not verified"),
        (approval.no_overage_verified, "no-overage behavior is not verified"),
        (approval.synthetic_public_payload_only, "only synthetic public payloads are allowed"),
        (approval.max_requests == 1, "request ceiling must be exactly one"),
        (counter == 0, "one-request circuit breaker is already consumed"),
    )
    for ok, reason in checks:
        if not ok:
            raise AdapterBlocked(reason)


def _validate_text(text: str) -> str:
    if not isinstance(text, str) or not text.strip():
        raise AdapterBlocked("input must be non-empty text")
    if len(text) > 2000:
        raise AdapterBlocked("synthetic input exceeds 2000 characters")
    if re.search(r"(?i)(api[_-]?key|token|password|secret)\\s*[:=]", text):
        raise AdapterBlocked("input resembles a credential")
    return text


class CloudflareWorkersAIAdapter:
    """One-request Workers AI adapter; model IDs require a reviewed allowlist."""

    def __init__(
        self, *, account_id: str, model_id: str, free_model_allowlist: tuple[str, ...],
        approval: LiveApproval = LiveApproval(), transport: Transport | None = None,
        timeout_seconds: float = 10.0,
    ) -> None:
        self.account_id = account_id
        self.model_id = model_id
        self.free_model_allowlist = frozenset(free_model_allowlist)
        self.approval = approval
        self.transport = transport
        self.timeout_seconds = timeout_seconds
        self._requests = 0

    def infer(self, text: str, token: str | None) -> ProviderResponse:
        _gate(self.approval, self._requests)
        text = _validate_text(text)
        if not re.fullmatch(r"[a-f0-9]{32}", self.account_id):
            raise AdapterBlocked("Cloudflare account ID is missing or malformed")
        if not re.fullmatch(r"@cf/[A-Za-z0-9_./-]+", self.model_id) or self.model_id not in self.free_model_allowlist:
            raise AdapterBlocked("model is not on the explicitly reviewed free-model allowlist")
        if not token or not token.strip():
            raise AdapterBlocked("Cloudflare credential is unavailable")
        if self.transport is None:
            raise AdapterBlocked("no approved transport is configured")
        if not 1 <= self.timeout_seconds <= 15:
            raise AdapterBlocked("timeout must be between 1 and 15 seconds")

        url = f"https://api.cloudflare.com/client/v4/accounts/{self.account_id}/ai/run/{self.model_id}"
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        payload = {"messages": [{"role": "user", "content": text}]}
        self._requests += 1
        try:
            result = self.transport(url, headers, payload, self.timeout_seconds)
        except Exception as exc:
            raise AdapterBlocked("Cloudflare request failed; provider details and credentials were suppressed") from None
        return ProviderResponse("cloudflare_workers_ai", "RESPONSE_RECEIVED", result)


class HuggingFaceZeroGPUAdapter:
    """Calls one owner-selected Gradio Space API; never assumes a generic endpoint."""

    def __init__(
        self, *, space: str, api_name: str, approval: LiveApproval = LiveApproval(),
        invoker: GradioInvoker | None = None, timeout_seconds: float = 20.0,
    ) -> None:
        self.space = space
        self.api_name = api_name
        self.approval = approval
        self.invoker = invoker
        self.timeout_seconds = timeout_seconds
        self._requests = 0

    def infer(self, text: str) -> ProviderResponse:
        _gate(self.approval, self._requests)
        text = _validate_text(text)
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", self.space):
            raise AdapterBlocked("an explicit Hugging Face owner/Space slug is required")
        if not self.api_name or not self.api_name.startswith("/"):
            raise AdapterBlocked("the Space's documented Gradio api_name is required")
        if self.invoker is None:
            raise AdapterBlocked("no approved Gradio client is configured")
        if not 1 <= self.timeout_seconds <= 20:
            raise AdapterBlocked("timeout must be between 1 and 20 seconds")
        # Public Space only: private authentication is deliberately not implemented.
        self._requests += 1
        try:
            result = self.invoker(self.space, self.api_name, text, self.timeout_seconds)
        except Exception:
            raise AdapterBlocked("Hugging Face request failed; provider details were suppressed") from None
        return ProviderResponse("huggingface_zerogpu", "RESPONSE_RECEIVED", result)
