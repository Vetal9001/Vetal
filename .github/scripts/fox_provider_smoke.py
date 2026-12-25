#!/usr/bin/env python3
"""One-shot, synthetic-payload provider smoke tests. No retries; never prints secrets or raw responses."""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

PAYLOAD = "Reply with exactly: FOX_PROVIDER_SMOKE_OK"
MAX_RESPONSE = 1_000_000


class SmokeError(Exception):
    pass


def request(url: str, *, method: str = "GET", headers: dict | None = None,
            body: dict | None = None, timeout: int = 20):
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            raw = response.read(MAX_RESPONSE + 1)
            if len(raw) > MAX_RESPONSE:
                raise SmokeError("response_too_large")
            return response.status, raw.decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        # Do not expose provider body; it can contain account or request details.
        raise SmokeError(f"http_{exc.code}") from None
    except Exception:
        raise SmokeError("network_or_timeout_error") from None


def cloudflare():
    account = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")
    token = os.environ.get("CLOUDFLARE_API_TOKEN", "")
    if not re.fullmatch(r"[a-fA-F0-9]{32}", account) or not token:
        raise SmokeError("cloudflare_credentials_missing_or_invalid")
    model = "@cf/zai-org/glm-4.7-flash"
    url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{urllib.parse.quote(model, safe='@/')}"
    started = time.monotonic()
    status, raw = request(
        url, method="POST",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        body={"messages": [{"role": "user", "content": PAYLOAD}], "max_tokens": 32},
        timeout=20,
    )
    elapsed = round((time.monotonic() - started) * 1000)
    try:
        parsed = json.loads(raw)
    except Exception:
        raise SmokeError("cloudflare_invalid_json") from None
    if status != 200 or parsed.get("success") is not True:
        raise SmokeError("cloudflare_provider_rejected_request")
    result = parsed.get("result")
    if not isinstance(result, dict):
        raise SmokeError("cloudflare_missing_result")
    usage = result.get("usage")
    print(json.dumps({
        "provider": "cloudflare_workers_ai", "status": "PASS",
        "http_status": status, "latency_ms": elapsed,
        "response_received": bool(result),
        "usage_fields": sorted(usage.keys()) if isinstance(usage, dict) else [],
        "model": model,
    }))


def huggingface():
    slug = os.environ.get("HF_SPACE_SLUG", "")
    host = os.environ.get("HF_SPACE_HOST", "")
    api_name = os.environ.get("HF_API_NAME", "")
    token = os.environ.get("HF_TOKEN", "")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", slug):
        raise SmokeError("hf_space_slug_missing_or_invalid")
    if not re.fullmatch(r"[A-Za-z0-9.-]+\.hf\.space", host):
        raise SmokeError("hf_space_host_missing_or_invalid")
    if not api_name.startswith("/") or len(api_name) > 160:
        raise SmokeError("hf_api_name_missing_or_invalid")

    headers = {"Authorization": f"Bearer {token}"} if token else {}
    meta_status, meta_raw = request(f"https://huggingface.co/api/spaces/{slug}", headers=headers, timeout=15)
    try:
        metadata = json.loads(meta_raw)
    except Exception:
        raise SmokeError("hf_metadata_invalid") from None
    tags = metadata.get("tags", [])
    if meta_status != 200 or not isinstance(tags, list) or not any("zerogpu" in str(tag).lower() for tag in tags):
        raise SmokeError("hf_space_not_verified_as_zerogpu")

    base = f"https://{host}"
    route = urllib.parse.quote(api_name.lstrip("/"), safe="/")
    started = time.monotonic()
    status, raw = request(
        f"{base}/gradio_api/call/{route}", method="POST",
        headers={**headers, "Content-Type": "application/json"},
        body={"data": [PAYLOAD]}, timeout=20,
    )
    try:
        event_id = json.loads(raw).get("event_id")
    except Exception:
        event_id = None
    if status != 200 or not isinstance(event_id, str) or not event_id:
        raise SmokeError("hf_queue_submission_failed")

    # One result stream request; no retry or resubmission.
    stream_status, stream = request(
        f"{base}/gradio_api/call/{route}/{urllib.parse.quote(event_id, safe='')}",
        headers=headers, timeout=60,
    )
    elapsed = round((time.monotonic() - started) * 1000)
    if stream_status != 200 or "event: complete" not in stream:
        raise SmokeError("hf_job_not_completed")
    print(json.dumps({
        "provider": "huggingface_zerogpu", "status": "PASS",
        "http_status": stream_status, "latency_ms": elapsed,
        "response_received": True, "space": slug, "api_name": api_name,
    }))


def main():
    selected = os.environ.get("SMOKE_PROVIDER", "")
    try:
        if selected == "cloudflare":
            cloudflare()
        elif selected == "huggingface":
            huggingface()
        else:
            raise SmokeError("unknown_provider")
    except SmokeError as exc:
        print(json.dumps({"provider": selected, "status": "BLOCKED_OR_FAILED", "reason": str(exc)}))
        sys.exit(1)


if __name__ == "__main__":
    main()
