# FOX MEDIA — compact project context

**Parent:** FOX MEDIA. **First channel:** DARK TRACE. **Recurring character:** NOCT. **Owner stage identity:** “Лис” (separate from channel and parent brand).

## Mission
Build a low-cost, highly automated faceless short-video operation. First niche: mysteries, documented real events, unusual facts, and human psychology. Publishing language: English. Prioritize factual integrity, distinctive storytelling, and quality over volume. Never promise virality.

## Brand and character
- DARK TRACE visual identity: INK NOIR — RED ACCENT; premium illustrated Dark Graphic Novel, not generic stock visuals, realistic 3D, childish cartoon, or toy-like plush.
- NOCT: original upright anthropomorphic fox investigator; tall, lean, composed, intelligent, mysterious. He participates in the story, handles evidence, interacts with environments, and may address the viewer; not a static overlay.
- Approved texture direction: T1 VELVET base, T2 PLUSH only for close-ups, interpreted within the illustrated style.
- Do not invent unapproved identity details or treat concept art as an approved reference.
- Keep FOX MEDIA, DARK TRACE, NOCT, and “Лис” distinct.

## Production gates
- 9:16; at least 1080×1920; H.264; 12–20 Mbps; AAC 48 kHz; target 60 FPS. 30 FPS only after explicit owner approval.
- Editorial score target ≥85/100; technical QC must PASS; no material factual, legal, privacy, or copyright issues.
- Inspect an actual rendered export. Scripts, storyboards, source code, and unit tests alone are not end-to-end evidence.
- Unknown or missing measurements must remain UNKNOWN; fail closed.

## Budget and authority
- Budget is 0 EUR. No paid APIs, subscriptions, credits, trials, auto-renewals, or paid compute.
- Never upload owner voice recordings to an unreviewed service. Voice-cloning research is allowed; recordings have not been supplied.
- Routine reversible development and tests may proceed in isolated branches. Merge, production deployment, publication, spending, credential/security changes, destructive actions, and material brand/voice decisions require explicit owner approval.
- No simulated publication or false monitoring claims.

## Roadmap
1. FOX WATCHDOG
2. FOX TREND RADAR
3. FOX PRODUCTION LINE
4. FOX PERFORMANCE LAB only after real publications and usable analytics.
FOX MEMORY is excluded/deferred.

## Current repository cautions
- Both `fox_ink_render.py` and `fox_render.py` exist. The former attempts forced alignment against final audio; the latter estimates word timings. Prefer the former for evaluation, not as production-verified.
- Existing setup omits PocketSphinx although `fox_voice.py` imports it for forced alignment.
- PR #3 (architecture/docs), PR #4 (QC hardening/tests), and PR #5 (execution sprint) are separate, unmerged proposals as of this context snapshot. Re-check live GitHub state before acting.
