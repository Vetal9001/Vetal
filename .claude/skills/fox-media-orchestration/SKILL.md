---
name: fox-media-orchestration
description: Coordinate FOX MEDIA tasks, inspect repository and PR state, choose the next safe implementation step, preserve owner approval gates, and produce concise evidence-based handoffs. Use when planning or continuing FOX MEDIA development, coordinating agents, or preparing a Claude work session.
---

# FOX MEDIA orchestration

1. Read `FOX_MEDIA_PROJECT_CONTEXT.md`; read `CLAUDE.md` for repository-wide operating rules.
2. Inspect live GitHub state before relying on old PR numbers, branch names, CI status, or documentation.
3. Identify existing implementation before proposing new files or features. Search code, tests, workflows, open PRs, and recent commits.
4. Classify each item as implemented, tested, deployed, verified in production, blocked, or unknown. Never promote a status without evidence.
5. Choose the smallest high-value change. Prefer implementation and tests over duplicate planning documents.
6. Keep changes in a focused branch and PR. Never merge, deploy, publish, spend, change production credentials, or perform destructive actions without explicit owner approval.
7. Keep budget at 0 EUR. If a proposed route needs paid compute, API access, credits, or subscription, stop and find a real free alternative or report the blocker.
8. Keep FOX WATCHDOG → FOX TREND RADAR → FOX PRODUCTION LINE → FOX PERFORMANCE LAB (after real analytics). Do not introduce FOX MEMORY.
9. Before handoff, report exact files/commits/PRs, tests and commands, evidence, remaining UNKNOWN items, cost, and one next action.

## Token discipline
- Read only the files needed for the current task.
- Do not repeat project history or reread unchanged large files.
- Keep durable facts in the project context/design files; keep procedures in Skills.
- If context is low, commit a coherent checkpoint and leave a concise continuation note.
