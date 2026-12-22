# FOX-COMPANY-SCORECARD-001 (21.12.2026)

Это самооценка исполнителя (CEO), не вердикт аудитора. Пересчёт: `python3 score.py scorecard.json`. Правила: PASS = полный вес, PARTIAL = половина, FAIL и UNVERIFIED = 0. Оценивается то, что работает сегодня: неслитый и невыложенный код не поднимает «боевые» критерии. Веса критериев внутри категорий выбраны мной, аудитор может их оспорить.

| Category | Weight | Score /100 | Points |
|---|---|---|---|
| Security and access control | 20 % | 50 | 10.0 |
| Reliability and fault tolerance | 20 % | 42 | 8.5 |
| Data integrity and auditability | 15 % | 27 | 4.0 |
| Functional correctness | 15 % | 63 | 9.5 |
| Production quality | 15 % | 40 | 6.0 |
| Automation and maintainability | 10 % | 55 | 5.5 |
| Cost and compliance | 5 % | 50 | 2.5 |

Weighted score: 46/100. Open P0/P1 blockers: 5. Rating: 46/100 (90+ BLOCKED)

## Security and access control
- PASS       (4) S1 no secrets in any git ref — L7 (pattern scan only)
- PASS       (4) S2 inbound authentication (webhook secret, owner-only, image studio OAuth) — test S01/S02, workerd E5, image-studio 100/100
- FAIL       (3) S3 default branch protected — L6
- FAIL       (2) S4 GitHub secret scanning enabled — L6
- FAIL       (2) S5 one-time setup secret removed — L2
- PASS       (2) S6 dependency audit of shipped code — image studio npm audit 0; desk has no dependencies
- UNVERIFIED (3) S7 least-privilege review of tokens and connectors — not performed

## Reliability and fault tolerance
- FAIL       (6) R1 deployed version free of known P1 defects — L1: d259a10 (NDX-01, duplicate audit race, old-version rows)
- PASS       (4) R2 fixed version passes failure tests (emulation + workerd, incl. process kill) — 126/126, E1-E13, 540/540, CI L8
- UNVERIFIED (3) R3 concurrency proven on real Cloudflare D1 — not run
- PARTIAL    (3) R4 recovery and rollback rehearsed on the live system — /reconcile tested in emulation; no live rollback rehearsal
- PASS       (2) R5 liveness signal from production — L4
- PARTIAL    (2) R6 production line survives interruption — reported by its thread (2 restarts); only unit tests re-run

## Data integrity and auditability
- PASS       (3) D1 audit hash chain verified on live data — FM-TG-LIVE-002: 24 rows recomputed (that thread report)
- FAIL       (3) D2 deployed code cannot write duplicate audit rows — test R2-07b fails on d259a10
- FAIL       (4) D3 publication registry holds real records — watchdog run: assets 0, packages 0, events 0
- FAIL       (3) D4 all components under version control — production line, watchdog, radar, renderer, architecture only in project files
- PARTIAL    (2) D5 approval bound to exact content — text posts yes; video: distribution gate probe FAIL

## Functional correctness
- PASS       (5) F1 all existing test suites pass — quality run: every suite PASS
- PARTIAL    (3) F2 CI runs tests on every component — 7 of 11 open PR branches have checks; project-files components none
- PASS       (3) F3 publish flow exercised on live Telegram (test channel) — FM-TG-LIVE-002 on d259a10
- FAIL       (2) F4 video publication path YouTube/TikTok — no adapter, no manual record flow used
- FAIL       (2) F5 Radar and Performance Lab usable — radar retro 3 mismatches, no data source; Perf Lab absent

## Production quality
- PASS       (4) Q1 technical QC of a real file — qc-real-file.log FM-001 v4
- FAIL       (3) Q2 factual claims sourced — FM-EP-001 12/13, FM-EP-002 11/14 FACT lines with < 2 non-encyclopedia sources (script source tags)
- FAIL       (3) Q3 character motion and anatomy accepted — owner rejected; rework in progress in its own thread
- PARTIAL    (2) Q4 independent audit PASS of a publishable video — FM-001 v4 PASS 92 (18.12), before the anatomy rejection
- UNVERIFIED (2) Q5 rights, licences and AI disclosure verified on platforms — C2PA private upload test not done
- PASS       (1) Q6 owner can review on iPhone — phone review copies <= 25 MB

## Automation and maintainability
- PASS       (3) A1 one-command reproducible test suite — quality/run_quality.py
- PARTIAL    (3) A2 code in git with reviewable history — bot/tools yes, production code no
- FAIL       (2) A3 single merged baseline — 11 open PRs, master = 18.12 backup
- PARTIAL    (2) A4 status documents current — FOX_PROJECT_STATUS stale

## Cost and compliance
- PARTIAL    (2) C1 0 EUR, free plans only — no paid resource created by Claude; billing pages not visible to Claude
- PARTIAL    (1.5) C2 usage against free limits monitored — monitor exists (L5), run manually
- PARTIAL    (1.5) C3 provider terms and platform rules reviewed — YouTube/TikTok AI rules read 19.12; not verified by upload
