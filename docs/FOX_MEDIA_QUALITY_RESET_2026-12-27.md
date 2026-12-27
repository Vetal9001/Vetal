# FOX MEDIA — Creative Quality Reset and Release Standard
Date: 2026-12-27
Owner direction: move DARK TRACE from technically rendered drafts to a defensible media-company product.
Status: binding production gate for this draft branch; no merge, deployment, paid service, or publication.

## 1. Immediate verdict on the current two renders

The successful GitHub Actions run proves that the renderer can export MP4 files. It does not prove that the output is a finished DARK TRACE episode.

Observed current state:
- FM-001 and FM-003 are 1080x1920, H.264, 60 fps, AAC 48 kHz, and pass the current automated technical checks.
- The visual language is predominantly procedural 2D illustration, repeated evidence cards, typography, and slow camera reframing.
- FM-003 scene functions return a still image/layer plus a camera move; this is not character animation or cinematic scene performance.
- FM-001 reuses procedural still-scene functions and does not contain the approved NOCT character.
- Neither render contains the current canonical NOCT as an animated, embodied, acting character.
- A PNG/image overlay is explicitly rejected as NOCT integration.

Decision: both MP4s are renderer/technical prototypes only. They are NOT release candidates, NOT approved examples of the target look, and must not be used as evidence that NOCT integration is complete. Do not spend further effort polishing the rejected overlay approach.

## 2. Non-negotiable NOCT integration definition

NOCT must exist inside the scene as a persistent, spatially grounded character — not as a logo, cutout, sticker, floating portrait, or static overlay.

Required:
1. Current owner-approved NOCT CANON LOCK is the sole design authority. No legacy names, designs, wardrobe, or unapproved reference assets.
2. A full-body, coherent character asset with consistent anatomy, fur silhouette, muzzle, ears, eyes, paws/hands, tail if included by canon, and stable proportions across shots.
3. A rig with body, head, neck, ears, jaw, eyes, shoulders, elbows, wrists, fingers, hips, knees, ankles, and feet. Face controls must support speech/phonemes and non-verbal expression.
4. Actual acting: walk and stop, turn toward evidence, sit/crouch, reach, pick up and examine a prop, point, place an object, and react subtly. Actions must be motivated by the script and the environment.
5. Contact and physics discipline: foot planting/IK, believable weight transfer, hand-object contact, no foot sliding, limb popping, clipping, double silhouettes, or unexplained prop teleportation.
6. Shot continuity: consistent scale, lighting, materials, screen direction, eyelines, and prop state across cuts.
7. NOCT must be lit by and cast/receive shadows in the same environment. Depth, occlusion, reflections where relevant, and camera perspective must match.
8. The approved visual language is T1 VELVET base with T2 PLUSH close-up treatment. T3 WILD INK is rejected. Do not make NOCT cute, cartoony, or generic.
9. The signature finger-motority beads may appear as a physical prop; their design must follow the approved canon and must not be replaced by a generic accessory.
10. No still PNG overlay may satisfy any of these requirements.

A practical implementation may use a reusable rigged 3D asset and a free/headless Blender render stage on GitHub Actions, subject to a feasibility spike. This is a proposed route, not a claim that the current runner already supports it. Do not introduce paid compute, paid assets, new accounts, external uploads, or new services.

## 3. Episode-level visual standard

Each episode must be conceived as a sequence of directed shots, not ten static illustrations with subtitles.

Every shot needs:
- a clear dramatic purpose and a visual event;
- a subject, foreground/background separation, motivated camera movement, and a readable focal point;
- meaningful motion in the scene (character, environment, evidence, camera, or a combination), not motion added solely to fake activity;
- designed transitions and continuity with adjacent shots;
- controlled typography and captions that never obscure the focal evidence;
- specific sound design: ambience, Foley, impacts, transitions, and restrained score where appropriate;
- a visual change or story beat often enough to maintain attention, without random cuts or overstimulation.

Evidence scenes must be historically defensible. Reconstructed actions must be labelled or framed as reconstruction when appropriate. No fabricated archival footage, fake documents presented as authentic, or invented details.

## 4. Creative and technical release gates

All gates are mandatory; technical success cannot compensate for creative failure.

A. Story and retention
- Hook lands immediately; no logo-first intro.
- Clear question, escalating evidence, meaningful reversals or discoveries, and a payoff.
- Every line advances story, context, evidence, or uncertainty.
- Captions are exact, readable, timed to speech, and proofread.
- Ending is earned and invites a specific thought, not a generic engagement plea.

B. Art direction
- Shot-by-shot storyboard approved internally before render.
- Consistent cinematic composition, materials, lighting, colour, and depth.
- No repetitive template/card sequence unless the story explicitly needs it.
- No low-detail placeholder art in a candidate presented for owner review.

C. Character performance
- NOCT passes the integration definition in section 2.
- Acting is intentional and synchronized with narration.
- No visible rig, geometry, animation, contact, or continuity defects.

D. Sound
- Narration is intelligible, natural, emotionally controlled, and correctly pronounced.
- Sound effects support actions and transitions; no generic noise bed as a substitute.
- Mix is checked on phone speaker and headphones; loudness/true peak targets remain within project specification.

E. Technical
- 9:16, at least 1080x1920, true 60 fps unless owner approves otherwise.
- H.264, target video bitrate 12–20 Mbps, AAC 48 kHz.
- No freezes, duplicate-frame holds caused by pipeline defects, dropped frames, A/V drift, clipping, subtitle clipping, or export corruption.
- Independent FFprobe and visual/audio QC of the exact final MP4; attach report and SHA-256.

F. Editorial / factual
- Primary sources and claim ledger checked.
- Separate fact, hypothesis, disputed claim, and reconstruction.
- Final editorial score at least 8.5/10; any critical factual or visual defect is an automatic fail.

G. Owner approval
- Exact final file, not just a script, storyboard, PR, or earlier version, must be shown to the owner.
- No upload, scheduling, publication, merge, or deployment without the relevant explicit approval.

## 5. Scoring rubric (0–10)

Score the actual finished video, not the effort or the renderer:
- 0–2: static slideshow, generic image sequence, PNG character overlay, broken story, or visibly unfinished prototype.
- 3–4: coherent draft but template-driven, weak motion/acting, repetitive visuals, or rough sound/edit.
- 5–6: watchable independent short with sound story structure and competent visuals, but not yet distinctive or consistently cinematic.
- 7–8: strong, original, polished short; deliberate direction, convincing motion, sound, pacing, and clear channel identity.
- 8.5–9.5: release-grade signature DARK TRACE episode; all gates pass and no material defects.
- 10: exceptional flagship-level work with distinctive storytelling, character performance, image-making, sound, and execution; no known material compromise.

A technical QC PASS is reported separately and never added to the creative score.

## 6. Required production sequence

1. Freeze the rejected PNG-overlay experiment and label current FM-001/FM-003 outputs TECHNICAL PROTOTYPES.
2. Reconcile the current NOCT CANON LOCK from the owner-approved source. Do not import older character documents blindly.
3. Run a feasibility spike for one short NOCT performance test: neutral idle, turn, walk-stop with planted feet, reach/grasp/examine one prop, and one short phoneme sequence. Use one controlled camera and a simple real environment.
4. Review the test for model fidelity, silhouette, fur/material response, rigging, foot contact, hand contact, facial performance, lighting, and frame pacing.
5. Only after the character test passes, build one complete 20–35 second scene with NOCT acting in an evidence environment.
6. Independently score the scene. If below 8.5/10, identify the exact defects and revise; do not scale the pipeline or mass-render episodes.
7. Produce one complete episode only after the scene test passes. Then run the full editorial, sound, technical, factual, and owner-approval gates.

## 7. Immediate stop conditions

Stop and report BLOCKED rather than presenting a weak substitute if:
- the only available route is a static PNG overlay;
- the current canon cannot be resolved from approved project sources;
- a usable rig/animation pipeline cannot be built within the 0 EUR constraint;
- quality requires paid credits, paid services, new accounts, or lowering owner-approved standards;
- actual video review has not been performed.

## 8. Next deliverable

The next deliverable is NOT another full-length slideshow. It is a single, short, fully animated NOCT performance proof inside a real scene, accompanied by:
- source/model and rig version;
- exact render settings and reproducible build instructions;
- a 60 fps MP4;
- contact sheet and frame samples;
- technical QC report;
- a concise independent creative score with blocking defects.

Until that proof passes, FM-001 and FM-003 remain non-release prototypes. Preserve the existing owner gates and 0 EUR policy.
