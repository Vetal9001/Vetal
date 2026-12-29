# QB-04

- Finding ID: QB-04
- Claim checked: master is protected.
- Method: Read the ruleset through the API.
- Evidence class: API
- Source: GitHub REST
- Collected (UTC): 2026-12-29T09:40Z
- Commit / deployment: ruleset 30297472, master 362b096
- Command / endpoint: GET repos/{repo}/rulesets/30297472; GET repos/{repo}/rules/branches/master
- File SHA-256: see SHA256SUMS
- Proposed status (not closed): **FIXED_NOT_VERIFIED (partial)**

## Result
Active: pull request required, deletion and force push blocked, required check `tests (unexpected failures and required checks)` (GitHub Actions), no bypass actors.

Not set: required reviews (0), up-to-date branch, **release gate is not a required check**.

## Limits
The required check's workflow (`fox-quality.yml`) does not exist on master. See FQ07_EVIDENCE.md. No ruleset was changed.
