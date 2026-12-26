#!/usr/bin/env python3
"""Read-only Cloudflare billing gate for FOX ROBOCOP. Never sends inference requests."""
from __future__ import annotations

import json
import math
import os
import re
import sys
import urllib.error
import urllib.request

API = "https://api.cloudflare.com/client/v4"
MAX_PAGES = 10
PER_PAGE = 50
TIMEOUT = 12
SAFE_ZERO_PRICE_STATES = {"Provisioned", "Cancelled", "Expired", "Failed"}


class PreflightBlocked(RuntimeError):
    pass


def _get_json(url: str, token: str) -> dict:
    request = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "User-Agent": "FOX-ROBOCOP-Cloudflare-Billing-Preflight/1.0",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            if response.status != 200:
                raise PreflightBlocked("cloudflare_read_api_rejected")
            raw = response.read(1_000_001)
            if len(raw) > 1_000_000:
                raise PreflightBlocked("cloudflare_response_too_large")
            payload = json.loads(raw.decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise PreflightBlocked(f"cloudflare_read_http_{exc.code}") from None
    except PreflightBlocked:
        raise
    except Exception:
        raise PreflightBlocked("cloudflare_read_network_or_json_error") from None
    if not isinstance(payload, dict) or payload.get("success") is not True:
        raise PreflightBlocked("cloudflare_read_api_unsuccessful")
    return payload


def evaluate_subscriptions(subscriptions: list[dict]) -> dict:
    paid = []
    unknown = []
    for item in subscriptions:
        if not isinstance(item, dict):
            raise PreflightBlocked("subscription_schema_invalid")
        price = item.get("price")
        state = item.get("state")
        if (
            not isinstance(price, (int, float))
            or isinstance(price, bool)
            or not math.isfinite(price)
            or price < 0
        ):
            unknown.append("price")
            continue
        if price > 0:
            paid.append(float(price))
        elif state not in SAFE_ZERO_PRICE_STATES:
            unknown.append("subscription_state")
    if unknown:
        raise PreflightBlocked("billing_state_not_provably_free")
    if paid:
        raise PreflightBlocked("paid_account_subscription_detected")
    return {"subscription_count": len(subscriptions), "positive_price_subscriptions": 0}


def run(account_id: str, token: str) -> dict:
    if not re.fullmatch(r"[a-fA-F0-9]{32}", account_id):
        raise PreflightBlocked("cloudflare_account_id_missing_or_invalid")
    if not token or len(token) < 20:
        raise PreflightBlocked("cloudflare_billing_read_token_missing_or_invalid")

    subscriptions = []
    for page in range(1, MAX_PAGES + 1):
        url = f"{API}/accounts/{account_id}/subscriptions?page={page}&per_page={PER_PAGE}"
        payload = _get_json(url, token)
        result = payload.get("result")
        info = payload.get("result_info") or {}
        if not isinstance(result, list) or not isinstance(info, dict):
            raise PreflightBlocked("subscription_list_schema_invalid")
        subscriptions.extend(result)
        total = info.get("total_count")
        if isinstance(total, int) and not isinstance(total, bool):
            if total > MAX_PAGES * PER_PAGE:
                raise PreflightBlocked("subscription_list_exceeds_safe_page_bound")
            if len(subscriptions) >= total:
                break
        elif len(result) < PER_PAGE:
            break
        elif page == MAX_PAGES:
            raise PreflightBlocked("subscription_pagination_incomplete")
    else:
        raise PreflightBlocked("subscription_pagination_incomplete")

    result = evaluate_subscriptions(subscriptions)
    return {
        "provider": "cloudflare",
        "status": "READ_ONLY_PREFLIGHT_PASS",
        "inference_request_sent": False,
        "account_subscription_count": result["subscription_count"],
        "positive_price_subscriptions": 0,
        "next_gate": "Workers AI inference remains disabled until owner reviews this result and separately approves one synthetic request.",
        "evidence": "Read-only GET of account subscriptions only; no POST, deployment, plan change, or billing mutation.",
    }


def main() -> int:
    try:
        report = run(
            os.environ.get("CLOUDFLARE_ACCOUNT_ID", ""),
            os.environ.get("CLOUDFLARE_BILLING_READ_TOKEN", ""),
        )
        print(json.dumps(report, sort_keys=True))
        return 0
    except PreflightBlocked as exc:
        print(json.dumps({
            "provider": "cloudflare",
            "status": "BLOCKED",
            "reason": str(exc),
            "inference_request_sent": False,
        }, sort_keys=True))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
