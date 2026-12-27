# NOCT — Rig, Face & Performance Implementation v1

**Status:** implementation specification; character asset/rig not yet complete.  
**Canon source:** owner-approved NOCT canon and current NOCT Character Bible. This document does not authorize a redesign.

## 1. Non-negotiable identity
Original near-3D vulpine investigator; T1 VELVET base and T2 PLUSH close-up treatment. Ink-black/graphite/cold-grey with restrained muted crimson; aged-paper eyes with crimson pupils; V-notch on the left ear; bipedal, lean, composed investigator; no clothing. No cute/cartoon proportions, no known-character imitation, no ad hoc costume/markings. NOCT's 17 cm finger-motority beads remain a separate prop asset: rounded ebonite plates, line between sides, weighted ends, one end engraved with an L.

## 2. Required deform and control rig
### Body / locomotion
- Root, pelvis, spine_01..03, chest, neck, head.
- Clavicle, upper_arm, forearm, wrist on both sides.
- Thigh, shin, ankle, ball and toe on both sides.
- Tail base + at least 4 deform segments with independent overlap controls.
- IK/FK switch for arms and legs; pole targets; foot roll; toe pivot; ground-contact controls.
- Weight shift, center-of-mass and planted-foot constraints. No sliding during planted phases.

### Hands / fingers
Each hand requires palm/metacarpal plus thumb and four fingers, each with proximal/middle/distal joints (thumb may use two phalanges). Independent curl, spread, opposition, pinch and fist controls. Fingertips need contact targets for props and evidence. No mitten-shaped hand substitute.

### Face / speech
- Jaw hinge and jaw-open control.
- Upper/lower lip deformation, mouth-corner controls, muzzle deformation.
- Phoneme/viseme set: REST, MBP, FV, AA, EE, IH, OH, OO, TH, L, WQ, CHSH.
- Eye aim L/R, blink L/R, eyelid upper/lower, brow/eye-socket expression controls.
- Ear aim/tilt and subtle asymmetry controls.
- Facial performance must support speech without losing muzzle/fox identity.

### Secondary motion
Fur groom/cache, ear lag, tail overlap, subtle breathing, head stabilization and prop inertia. Secondary motion must not cause silhouette popping or character identity drift.

## 3. Required performance clips
1. Neutral idle + breathing (10 s).
2. Walk toward camera, stop, planted turn (8 s).
3. Inspect and pick up evidence with visible finger closure (6 s).
4. Point to a specific document line without penetrating the page (4 s).
5. Manipulate the finger-motority beads (6 s).
6. Speak a 10-second phoneme-rich English line with visemes and blinks.
7. Sit and stand; crouch and recover (8 s).
8. Reach, grasp, release and transfer a small prop between hands (8 s).

## 4. Asset acceptance
- Approved source mesh and texture set; stable topology and UVs.
- Named armature with required bones and control collections.
- Weight paint validation: no unweighted vertices, no catastrophic deformation, no cross-limb influence.
- Facial shape keys or equivalent rig controls; tested viseme coverage.
- Groom caches and render compatibility.
- One immutable asset version + SHA-256, license/source record and turntable evidence.
- Blender version and rig-builder version pinned in manifest.

## 5. QC gates
- Hands: all digits independently articulate; pinch/grasp/release tested.
- Mouth: all visemes visible and lip-sync aligned to actual voice timing.
- Feet: planted-foot drift under 1 cm in world space during contact windows (target; measured after scale calibration).
- Props: no visible interpenetration; contact points remain stable.
- Character: silhouette, eyes, muzzle, ear notch, fur and proportions match approved canon.
- Temporal: no popping, double silhouette, mesh collapse or discontinuous groom.
- Human visual review required before asset promotion.

## 6. Honest blocker
The repository's existing Blender proof-of-capability explicitly omits NOCT because there is no approved 3D character mesh. A skeleton specification or empty armature is not a finished character. The rig cannot be production-completed until an approved mesh/texture/groom asset exists. The next deliverable is an asset-readiness report and a rigged test asset; no fake completion via PNG overlay or unrelated stock fox model is permitted.
