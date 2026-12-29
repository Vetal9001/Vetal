# Change after the evidence was collected (affects QB-01)

- 2026-12-29T09:44:07Z, approved by the owner on a decision card (AUTHOR claim): the queue-cancel defect from PR_DELTA_REVIEW.md was fixed and deployed.
- Live version is now 2ecac154-73b6-4543-9c73-9fa4f0df6374 (previous: 03c661c8, available for rollback).
- Live code = commit 2586918 + queue-cancel-on-2586918.patch. The patch is not merged and has no commit on GitHub of its own.
- Live index.js sha256: 1616733f19daa38ba586b9555abade8834c30758709f60a7979fc7f7d5ded528. Content downloaded from Cloudflare equals the local build; bindings and cron unchanged.
- Against the previous live bundle exactly three lines differ. 190 of 190 local tests passed; real Telegram was not exercised.
