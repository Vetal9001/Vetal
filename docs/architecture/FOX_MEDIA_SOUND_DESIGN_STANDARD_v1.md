# FOX MEDIA Sound Design Standard v1

## Objective
Treat sound as a retention and storytelling layer, not a final loudness pass. The mix must keep narration intelligible on phone speakers and headphones while creating a distinct DARK TRACE / NOCT sonic identity.

## Track architecture
Every shot may contain:
1. **Voice (priority):** clean, close, controlled narration. Remove noise and mouth clicks where practical; high-pass rumble; restrained corrective EQ; compression for intelligibility; de-ess only when measured sibilance requires it.
2. **Music:** original or properly licensed, never assumed safe merely because it is available online. Use restrained low-frequency beds and evolving tension; automate/duck under speech.
3. **Ambience:** location-specific room tone, wind, electrical hum, rain, crowd or environmental texture. Avoid generic constant noise.
4. **Foley / SFX:** motivated events synchronized to visual actions: paper, evidence handling, footsteps, object placement, transitions and restrained impact accents.

## Mix policy
- Voice is the foreground reference. Music and ambience must not compete in the 1–4 kHz intelligibility region.
- Automatic sidechain ducking is a starting point; editorial automation must refine entrances, exits and pauses.
- No constant trailer booms, random whooshes or over-compressed music.
- Build tension through contrast: controlled silence, sparse detail, short transient accents and evolving ambience.
- Use mono-compatible stereo placement; preserve centered dialogue.
- Do not use a fixed LUFS target as a substitute for listening. Initial short-form target: -14 LUFS integrated, true peak at or below -1.5 dBTP; verify platform playback and avoid clipping. The final target may be adapted per platform only after measured tests.
- Master audio: 48 kHz; AAC 192 kb/s or better for delivery. Intermediate mix: 24-bit PCM WAV where supported.

## DARK TRACE signature palette
- **Investigation:** close paper movement, pencil/marker detail, subtle room tone, restrained low pulse.
- **Discovery:** a small tonal lift or focused transient; no exaggerated cinematic hit.
- **Contradiction / reveal:** brief reduction of ambience or music, then one precise accent.
- **NOCT presence:** subtle tactile bead movement, controlled steps, quiet fabric-free body/prop contact; do not invent clothing sounds.
- **Outro / Telegram funnel:** short sonic motif, never louder than narration.

## QC gates
- Check on phone speaker, earbuds and headphones.
- Check speech intelligibility at low playback volume.
- Check mono fold-down, clipping, abrupt edits, phase cancellation and tail truncation.
- Listen to the first 2 seconds, every speech pause, every transition and the final 2 seconds.
- Report integrated loudness, true peak, loudness range, sample rate, codec, duration and missing/overlapping assets.
- No generated/stock audio or external upload unless license, terms and owner approval are explicit.

## Current implementation boundary
`sound_design.py` provides a deterministic layered FFmpeg stem builder with voice-priority processing, music/ambience/SFX layering, voice-triggered ducking and loudness control. It does not create sound assets, perform perceptual listening, or certify emotional impact. Human editorial QC remains mandatory.
