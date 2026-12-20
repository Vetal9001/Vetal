# FOX MEDIA — compact project context

**Parent:** FOX MEDIA. **First channel:** DARK TRACE. **Recurring character:** NOCT. **Owner stage identity:** “Лис” (separate from channel and parent brand).

## Mission
Build a low-cost, highly automated faceless short-video operation. First niche: mysteries, documented real events, unusual facts, and human psychology. English is the primary publishing language for the first DARK TRACE channel. Accept rough story seeds in Russian or another language; the owner should not need to write a polished brief. Prioritize factual integrity, distinctive storytelling, and quality over volume. Never promise virality.

## Multilingual input and production
- Owner input may be only a few rough phrases in Russian. Treat them as a creative seed, not as verified facts or a finished script.
- Claude expands the seed into a story brief, identifies missing factual claims, researches and builds one language-independent fact/claim ledger before scripting.
- English remains the default master publishing version for DARK TRACE. Russian is an accepted source/input language and can also be an output language when explicitly included in the release brief. Add Czech or other requested languages as separate localized versions, not automatic literal translations.
- For each requested language, adapt hook, idiom, sentence length, rhythm, cultural references, CTA, captions, titles and metadata to natural spoken usage while preserving the same verified facts and uncertainty labels.
- Maintain a translation/localization map for names, places, dates, specialist terms and pronunciation. Generate language-specific narration text, subtitle files, platform copy and TTS pronunciation notes.
- Mark language QA honestly: automated review is not native-speaker certification. Flag ambiguous idioms, names and high-risk claims for human review; do not mark localization as native-reviewed without evidence.
- Keep one canonical fact base and version links across all language variants. A language variant must never introduce a new factual claim absent from the shared dossier.
- Do not upload owner voice recordings to any service without explicit approval of that service and data handling. Text in Russian is not authorization to clone the owner's voice.
- Create separate platform-native adaptations within each requested language. Do not multiply languages/platforms beyond what can pass editorial and technical QC.

## Brand and character
- DARK TRACE visual identity: INK NOIR — RED ACCENT; premium illustrated Dark Graphic Novel, not generic stock visuals, realistic 3D, childish cartoon, or toy-like plush.
- NOCT: original upright anthropomorphic fox investigator; tall, lean, composed, intelligent, mysterious. He participates in the story, handles evidence, interacts with environments, and may address the viewer; not a static overlay.
- NOCT's compact narrative biography, motive, flaw, code, recurring mystery and voice are defined in `FOX_MEDIA_DESIGN.md` and the NOCT character bible. Keep character development consistent without turning every episode into an origin-story dump.
- Approved texture direction: T1 VELVET base, T2 PLUSH only for close-ups, interpreted within the illustrated style.
- Do not invent unapproved visual identity details or treat concept art as an approved reference.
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


## One-time NOCT owner-reference process
- Owner-supplied personal media is used only when explicitly provided for NOCT development. It is not a continuous Google Photos/iCloud integration, recurring sync, background scan, or standing permission to access a cloud library.
- Current approved source for this stage: the single owner-uploaded clip `IMG_7227.mp4`. Use only that clip until the owner supplies more material.
- Record observable cues separately from interpretations. Do not infer stable personality, values, humour, social behaviour or vocal traits from insufficient evidence.
- Do not copy the owner's identity, face, voice, clothing, room, or private details into NOCT. Do not turn incidental scene details into permanent character props without explicit approval.
- Once the owner-reference phase is complete, preserve only the approved written character profile and production guidance in the repository. Do not revisit cloud photos or request ongoing access unless the owner explicitly asks.
