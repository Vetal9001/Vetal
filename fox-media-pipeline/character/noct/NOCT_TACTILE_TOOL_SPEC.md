# NOCT tactile finger-motority tool — canonical prop v1

## Purpose
A functional tactile/motor-skill object carried by NOCT. It is not jewellery, prayer beads, a bracelet, or a necklace.

## Locked design constraints
- Overall end-to-end length: approximately 170 mm.
- Two compact weighted ebonite end pieces.
- A thin, continuous monofilament line between the ends.
- Rounded, flattened ebonite plates threaded along the line; they must read as small tactile plates, not spherical beads.
- One end piece carries a clearly legible engraved/inlaid capital L.
- Deep graphite-black satin ebonite; restrained highlights; no bright metal, decorative charms, or ornamental chain.
- No wrist loop and no necklace geometry.

## Interaction constraints
- The prop is a separate reusable asset, not regenerated as part of NOCT's body.
- Named attachment anchors: GRIP_LEFT, GRIP_RIGHT, CORD_CENTER.
- The hand rig must hold an end weight with thumb/index opposition; the remaining line and plates hang under gravity.
- Finger contact must be collision-aware. No finger-through-object intersections, cord clipping through fur, or rigidly frozen dangling sections.
- When idle, the prop may be visible but need not be manipulated.

## Build status
The Blender builder creates a first standalone geometry/proportion prototype, GLB export, and preview. It is not yet a final sculpted production prop. The L is currently represented by a shallow contrasting glyph; a true boolean-cut engraving and final hand-rig constraints remain follow-up work.

## Acceptance checks
1. End-to-end length measures 0.170 m.
2. Exactly two weighted end pieces and seven tactile plates exist in the prototype.
3. Monofilament is continuous and visible between the ends.
4. The capital L is on one outward-facing end weight and readable in the preview.
5. The prop remains a separate collection and exports independently as GLB.
6. No jewelry/necklace/wrist-loop interpretation appears in the asset.
7. Grip anchors exist for later hand-rig attachment.
