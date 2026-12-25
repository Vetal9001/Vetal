#!/usr/bin/env python3
"""One-shot synthetic provider tests; HF requires CUDA attestation, CF reports inference only."""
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
EXPECTED = "FOX_PROVIDER_SMOKE_OK"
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
        raise SmokeError(f"http_{exc.code}") from None
    except SmokeError:
        raise
    except Exception:
        raise SmokeError("network_or_timeout_error") from None


def emit(report: dict) -> None:
    safe = json.dumps(report, sort_keys=True)
    print(safe)
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        # Only sanitized, bounded fields are written; never include raw provider output.
        lines = [
            "## FOX ROBOCOP — live provider smoke result",
            "",
            f"- Provider: `{report.get('provider', 'unknown')}`",
            f"- Status: **{report.get('status', 'UNKNOWN')}**",
            f"- Execution class: `{report.get('execution_class', 'NOT_ATTESTED')}`",
            f"- Latency: {report.get('latency_ms', 'n/a')} ms",
            f"- Evidence: {report.get('evidence', 'none')}",
            "",
        ]
        with open(summary_path, "a", encoding="utf-8") as summary:
            summary.write("\n".join(lines))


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
        body={"messages": [{"role": "user", "content": PAYLOAD}], "max_completion_tokens": 32, "temperature": 0},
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

    # Current GLM-4.7-Flash endpoint documents an OpenAI-style choices[] response.
    choices = result.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        raise SmokeError("cloudflare_missing_completion_choices")
    message = choices[0].get("message")
    answer = message.get("content") if isinstance(message, dict) else None
    if not isinstance(answer, str) or answer.strip() != EXPECTED:
        raise SmokeError("cloudflare_output_mismatch")

    usage = result.get("usage")
    emit({
        "provider": "cloudflare_workers_ai", "status": "PASS",
        "execution_class": "HOSTED_MODEL_INFERENCE_CONFIRMED_GPU_DEVICE_UNATTESTED",
        "http_status": status, "latency_ms": elapsed,
        "output_validated": True,
        "usage_fields": sorted(usage.keys()) if isinstance(usage, dict) else [],
        "model": model,
        "evidence": "Exact synthetic completion returned by the selected hosted model; API does not expose per-request GPU device attestation.",
    })


def _complete_payload(stream: str):
    data_lines = []
    in_complete_event = False
    for line in stream.splitlines():
        if line.startswith("event:"):
            in_complete_event = line.partition(":")[2].strip() == "complete"
            data_lines = []
        elif in_complete_event and line.startswith("data:"):
            data_lines.append(line.partition(":")[2].strip())
            if data_lines[-1]:
                try:
                    return json.loads("\n".join(data_lines))
                except json.JSONDecodeError:
                    continue
    raise SmokeError("hf_completion_payload_missing_or_invalid")


def validate_hf_attestation(payload: object) -> tuple[str, float]:
    if not isinstance(payload, dict):
        raise SmokeError("hf_gpu_attestation_not_json")
    gpu_name = payload.get("gpu_name")
    runtime_ms = payload.get("gpu_runtime_ms")
    checksum = payload.get("checksum")
    if (payload.get("status") != "PASS" or not isinstance(payload.get("device"), str) or not payload.get("device").startswith("cuda")
            or payload.get("cuda_available") is not True
            or not isinstance(gpu_name, str) or not gpu_name.strip()
            or not isinstance(runtime_ms, (int, float)) or not 0 < runtime_ms <= 20_000
            or not isinstance(checksum, (int, float))
            or payload.get("challenge") != EXPECTED):
        raise SmokeError("hf_real_cuda_attestation_failed")
    return re.sub(r"[^A-Za-z0-9 ._()+-]", "?", gpu_name)[:120], float(runtime_ms)


def huggingface():
    slug = os.environ.get("HF_SPACE_SLUG", "")
    host = os.environ.get("HF_SPACE_HOST", "")
    api_name = os.environ.get("HF_API_NAME", "")
    token = os.environ.get("HF_TOKEN", "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", slug):
        raise SmokeError("hf_space_slug_missing_or_invalid")
    if not re.fullmatch(r"[A-Za-z0-9.-]+\.hf\.space", host):
        raise SmokeError("hf_space_host_missing_or_invalid")
    if api_name != "/robocop_gpu_attestation":
        raise SmokeError("hf_api_contract_must_be_robocop_gpu_attestation")
    # Public owner-controlled Spaces need no token; an optional token supports gated setups.
    metadata_headers = {"Authorization": f"Bearer {token}"} if token else {}
    space_headers = {"X-HF-Authorization": f"Bearer {token}"} if token else {}
    meta_status, meta_raw = request(f"https://huggingface.co/api/spaces/{slug}", headers=metadata_headers, timeout=15)
    try:
        metadata = json.loads(meta_raw)
    except Exception:
        raise SmokeError("hf_metadata_invalid") from None
    tags = metadata.get("tags", [])
    if meta_status != 200 or metadata.get("private") is not False:
        raise SmokeError("hf_space_must_be_public_and_metadata_readable")
    if not isinstance(tags, list) or not any("zerogpu" in str(tag).lower() for tag in tags):
        raise SmokeError("hf_space_not_verified_as_zerogpu")

    base = f"https://{host}"
    started = time.monotonic()
    status, raw = request(
        f"{base}/gradio_api/call/robocop_gpu_attestation", method="POST",
        headers={**space_headers, "Content-Type": "application/json"},
        body={"data": [EXPECTED]}, timeout=20,
    )
    try:
        event_id = json.loads(raw).get("event_id")
    except Exception:
        event_id = None
    if status != 200 or not isinstance(event_id, str) or not event_id:
        raise SmokeError("hf_queue_submission_failed")

    stream_status, stream = request(
        f"{base}/gradio_api/call/robocop_gpu_attestation/{urllib.parse.quote(event_id, safe='')}",
        headers=space_headers, timeout=60,
    )
    elapsed = round((time.monotonic() - started) * 1000)
    if stream_status != 200 or "event: complete" not in stream:
        raise SmokeError("hf_job_not_completed")

    payload = _complete_payload(stream)
    if isinstance(payload, list) and len(payload) == 1:
        payload = payload[0]
    gpu_name, runtime_ms = validate_hf_attestation(payload)

    emit({
        "provider": "huggingface_zerogpu", "status": "PASS",
        "execution_class": "REMOTE_CUDA_GPU_EXECUTION_ATTESTED_BY_SPACE",
        "http_status": stream_status, "latency_ms": elapsed,
        "gpu_name": gpu_name[:120], "gpu_runtime_ms": runtime_ms,
        "checksum_valid": True, "space": slug, "api_name": api_name,
        "evidence": "Space returned CUDA device, GPU name, synchronized CUDA workload duration and deterministic checksum from inside @spaces.GPU.",
    })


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
        emit({"provider": selected, "status": "BLOCKED_OR_FAILED", "reason": str(exc)})
        sys.exit(1)


if __name__ == "__main__":
    main()
