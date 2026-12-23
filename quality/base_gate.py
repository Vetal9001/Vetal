#!/usr/bin/env python3
"""Trusted default-branch gate helpers.

The PR workflow is untrusted input. This module runs only from the default branch
under pull_request_target, reads PR changes as data, and verifies the test job
for the exact PR head SHA through the GitHub Actions API.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys
import time
import urllib.parse
import urllib.request


TEST_WORKFLOW_PATH = ".github/workflows/fox-quality.yml"
TEST_JOB_NAME = "tests (unexpected failures and required checks)"


class GateError(RuntimeError):
    pass


def is_protected_path(path: str) -> bool:
    """Files that define or execute the trusted test/gate system cannot change in an ordinary PR."""
    p = pathlib.PurePosixPath(path).as_posix()
    name, parts = p.rsplit("/", 1)[-1], p.split("/")
    # These change what the test commands really do without touching a test file.
    if name == ".npmrc" or "node_modules" in parts or p in ("package.json", "package-lock.json"):
        return True
    if p.startswith("noct-desk/") and (name.startswith(("wrangler.", ".dev.vars")) or p.startswith("noct-desk/tools/")):
        return True
    if p.startswith(".github/"):
        return True
    if p.startswith("quality/"):
        return True
    if p.startswith(("noct-desk/test/", "noct-desk/test-d1/", "noct-desk/test-local/")):
        return True
    if p in ("noct-desk/package.json", "noct-desk/package-lock.json"):
        return True
    return False


def protected_changes(paths: list[str]) -> list[str]:
    return sorted({p for p in paths if p and is_protected_path(p)})


def check_paths_file(path: str) -> list[str]:
    # NUL-separated output of `git diff -z --no-renames --name-only`: nothing is quoted and a rename shows both paths.
    data = pathlib.Path(path).read_bytes().decode("utf-8", "surrogateescape")
    changed = [p for p in data.split("\0") if p]
    if data and not data.endswith("\0"):
        raise GateError("changed-file list is not NUL separated (git diff -z is required)")
    blocked = protected_changes(changed)
    if blocked:
        raise GateError("PR changes trusted CI/test files: " + ", ".join(blocked))
    return changed


def _workflow_path(run: dict) -> str:
    return str(run.get("path", "")).split("@", 1)[0]


def verify_test_job(runs_payload: dict, head_sha: str, jobs_fetcher) -> dict:
    """Require the latest fox-quality run for this exact PR head to finish its trusted tests job successfully."""
    runs = runs_payload.get("workflow_runs")
    if not isinstance(runs, list):
        raise GateError("GitHub Actions API response has no workflow_runs list")
    candidates = [
        r for r in runs
        if isinstance(r, dict)
        and r.get("head_sha") == head_sha
        and r.get("event") == "pull_request"
        and _workflow_path(r) == TEST_WORKFLOW_PATH
        and isinstance(r.get("id"), int)
    ]
    if not candidates:
        raise GateError(f"no {TEST_WORKFLOW_PATH} pull_request run for exact head SHA {head_sha}")
    candidates.sort(key=lambda r: (str(r.get("created_at", "")), int(r.get("run_number", 0)), int(r.get("run_attempt", 1)), int(r.get("id", 0))), reverse=True)
    run = candidates[0]
    if run.get("status") != "completed":
        raise GateError(f"latest test workflow run {run['id']} is not completed")
    jobs_payload = jobs_fetcher(run["id"])
    jobs = jobs_payload.get("jobs")
    if not isinstance(jobs, list):
        raise GateError("GitHub Actions jobs API response has no jobs list")
    matches = [j for j in jobs if isinstance(j, dict) and j.get("name") == TEST_JOB_NAME]
    if len(matches) != 1:
        raise GateError(f"expected exactly one '{TEST_JOB_NAME}' job, found {len(matches)}")
    job = matches[0]
    if job.get("status") != "completed":
        raise GateError(f"trusted tests job is not completed (status={job.get('status')!r})")
    if job.get("conclusion") != "success":
        raise GateError(f"trusted tests job did not succeed (conclusion={job.get('conclusion')!r})")
    return {"run_id": run["id"], "head_sha": head_sha, "job": TEST_JOB_NAME, "conclusion": "success"}


def github_get_json(url: str, token: str) -> dict:
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "FOX-MEDIA-trusted-release-gate",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        raise GateError(f"GitHub Actions API request failed: {type(exc).__name__}: {exc}") from exc
    if not isinstance(payload, dict):
        raise GateError("GitHub Actions API returned a non-object response")
    return payload


def verify_tests_from_github(head_sha: str, wait_seconds: int = 600, poll_seconds: int = 15) -> dict:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    repo = os.environ.get("GITHUB_REPOSITORY")
    api = os.environ.get("GITHUB_API_URL", "https://api.github.com").rstrip("/")
    if not token or not repo:
        raise GateError("GITHUB_TOKEN and GITHUB_REPOSITORY are required")
    query = urllib.parse.urlencode({"head_sha": head_sha, "event": "pull_request", "per_page": 100})
    runs_url = f"{api}/repos/{repo}/actions/workflows/fox-quality.yml/runs?{query}"
    deadline = time.monotonic() + max(0, wait_seconds)
    while True:
        runs = github_get_json(runs_url, token)
        try:
            return verify_test_job(
                runs,
                head_sha,
                lambda run_id: github_get_json(f"{api}/repos/{repo}/actions/runs/{run_id}/jobs?per_page=100", token),
            )
        except GateError as exc:
            message = str(exc)
            retryable = (
                message.startswith("no .github/workflows/fox-quality.yml")
                or "is not completed" in message
                or "job is not completed" in message
            )
            if not retryable or time.monotonic() >= deadline:
                raise
            time.sleep(min(poll_seconds, max(0, deadline - time.monotonic())))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check-paths", help="newline-delimited git diff --name-only output")
    ap.add_argument("--verify-tests", action="store_true")
    ap.add_argument("--head-sha")
    ap.add_argument("--wait-seconds", type=int, default=600)
    args = ap.parse_args(argv)
    try:
        if args.check_paths:
            changed = check_paths_file(args.check_paths)
            blocked = protected_changes(changed)
            print("TRUSTED FILE CHECK: BLOCKED" if blocked else "TRUSTED FILE CHECK: PASS")
            if blocked:
                for p in blocked:
                    print(" -", p)
                return 1
        if args.verify_tests:
            if not args.head_sha:
                raise GateError("--verify-tests requires --head-sha")
            result = verify_tests_from_github(args.head_sha, args.wait_seconds)
            print("TRUSTED TESTS: PASS " + json.dumps(result, sort_keys=True))
        if not args.check_paths and not args.verify_tests:
            ap.error("select --check-paths and/or --verify-tests")
        return 0
    except (OSError, GateError, ValueError) as exc:
        print("TRUSTED RELEASE GATE: BLOCKED -", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
