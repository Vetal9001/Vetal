# Read-only checks, 2026-12-21 ~22:30-23:20 UTC (run by Claude; repeatable with the commands named)
L1 Deployed Worker noct-desk: desk.js of commit d259a10 found verbatim in the deployed script (CF API GET .../scripts/noct-desk/content/v2).
L2 Worker settings: PUBLISH_ENABLED=true, BOT_ENABLED=true, SETUP_MODE=false; secret SETUP_KEY still present (CF API GET .../settings).
L3 Production D1 (SELECT only): inbox 27 (0 not DONE), drafts 4 (0 UNKNOWN), outbox 40 (1 not SENT: cp:2026-12-19 SAFE_REPEAT FAILED "owner not configured"), audit_log 24, paused=0, explicit indexes 0.
L4 Heartbeat and checkpoint outbox rows SENT for 2026-12-19 (hb), 20 and 21 (cp, hb).
L5 Account D1 usage 2026-12-21 (GraphQL analytics, noct-desk/tools/d1_budget_monitor.py without --arm): rowsRead 202 774, rowsWritten 8. Limits of the Free plan: 5 000 000 read / 100 000 written per day.
L6 GitHub (gh api): repository public; default branch master NOT protected; secret_scanning disabled; open pull requests 1-11, none merged; PRs 1, 3, 5, 10 have no CI check runs.
L7 Secret pattern scan over `git log --all -p` (Telegram bot token, GitHub PAT, sk-, AKIA, private key): 0 hits.
L8 GitHub Actions on commit a2df920: workflow "NOCT Desk tests" success (push and pull_request); log shows "# pass 126", "Ran 4 tests", "540/540 rounds ok", "RESULT PASS (14/14)". Run: https://github.com/Vetal9001/Vetal/actions/runs/50920031889
L9 desk.js coverage on a2df920 (node --test --experimental-test-coverage): lines 98.54 %, branches 88.93 %.
L10 Harness sensitivity: the same workerd harness run with d259a10 desk.js fails at round 0 (draft stays PUBLISHING).
L11 Audit export v1.2 (branch claude/project-thread-6iyoas, ddb799d, another thread's work): test_lab.py 69/69, test_export.py 12/12 re-run here (log audit-export-lab.log).
