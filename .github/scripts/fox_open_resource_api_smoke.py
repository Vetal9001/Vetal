#!/usr/bin/env python3
"""Bounded public-data API smoke tests. No credentials, retries, or user payloads."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

MAX_BYTES = 2_000_000
TIMEOUT_SECONDS = 15
USER_AGENT = "FOX-ROBOCOP-Open-Resource-Intelligence/0.1"

TARGETS = {
    "eurostat": (
        "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
        "nama_10_gdp?geo=CZ&na_item=B1GQ&unit=CLV10_MEUR&time=2024"
    ),
    "nasa_images": (
        "https://images-api.nasa.gov/search?q=apollo%2011&media_type=image&page_size=1"
    ),
    "huggingface_datasets": (
        "https://huggingface.co/api/datasets?limit=1&sort=downloads"
    ),
}


def get_json(url: str):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        if response.status != 200:
            raise RuntimeError(f"http_{response.status}")
        raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise RuntimeError("response_too_large")
        return json.loads(raw.decode("utf-8")), len(raw), response.status


def validate(name: str, payload) -> None:
    if name == "eurostat":
        if not isinstance(payload, dict) or not isinstance(payload.get("id"), list) or "value" not in payload:
            raise ValueError("unexpected_eurostat_jsonstat_schema")
    elif name == "nasa_images":
        collection = payload.get("collection") if isinstance(payload, dict) else None
        if not isinstance(collection, dict) or not isinstance(collection.get("items"), list):
            raise ValueError("unexpected_nasa_images_schema")
    elif name == "huggingface_datasets":
        if not isinstance(payload, list) or (payload and not isinstance(payload[0], dict)):
            raise ValueError("unexpected_huggingface_dataset_catalog_schema")
    else:
        raise ValueError("unknown_target")


def main() -> int:
    reports = []
    failures = 0
    for name, url in TARGETS.items():
        started = time.monotonic()
        try:
            payload, size, status = get_json(url)
            validate(name, payload)
            report = {
                "source": name,
                "status": "PASS",
                "http_status": status,
                "latency_ms": round((time.monotonic() - started) * 1000),
                "response_bytes": size,
                "schema": "validated",
            }
        except urllib.error.HTTPError as exc:
            failures += 1
            report = {"source": name, "status": "FAIL", "reason": f"http_{exc.code}"}
        except Exception as exc:
            failures += 1
            reason = str(exc).replace("\n", " ")[:120]
            report = {"source": name, "status": "FAIL", "reason": reason}
        reports.append(report)

    output = {
        "suite": "FOX_OPEN_RESOURCE_INTELLIGENCE_PUBLIC_API_SMOKE",
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "result": "PASS" if failures == 0 else "PARTIAL_OR_FAIL",
        "passed": sum(item["status"] == "PASS" for item in reports),
        "failed": failures,
        "targets": reports,
    }
    print(json.dumps(output, sort_keys=True))
    summary = __import__("os").environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write("# FOX OPEN RESOURCE INTELLIGENCE — Public API smoke\n\n")
            handle.write(f"- Result: **{output['result']}**\n")
            handle.write(f"- Passed: {output['passed']} / {len(reports)}\n\n")
            handle.write("| Source | Status | HTTP | Latency | Bytes |\n|---|---:|---:|---:|---:|\n")
            for item in reports:
                handle.write(
                    f"| {item['source']} | {item['status']} | "
                    f"{item.get('http_status', '—')} | {item.get('latency_ms', '—')} ms | "
                    f"{item.get('response_bytes', '—')} |\n"
                )
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
