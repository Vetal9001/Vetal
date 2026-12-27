"""FM-001 v4 candidate storyboard mapping.
Reuses existing original procedural illustration functions but aligns exactly
10 scenes to the 10-beat v4 editorial candidate. No legacy character assets.
"""
import fm001_scenes as base

SCENES=[
    (base.s03_tent,base.s03_dyn),
    (base.s01_ridge,None),
    (base.s03_tent,base.s03_dyn),
    (base.s04_tracks,base.s04_dyn),
    (base.s05_inside,base.s05_dyn),
    (base.s06_doc,base.s06_dyn),
    (base.s07_board,base.s07_dyn),
    (base.s08_diagram,base.s08_dyn),
    (base.s09_slide,base.s09_dyn),
    (base.s10_mountain,base.s10_dyn),
]

STORYBOARD=[
 ("01 Tent cut from inside","A close, tense view of the tent slit on a frozen mountain slope.","Immediate evidence image; push in before any logo."),
 ("02 February 1959","Nine hikers as silhouettes on an exposed Ural ridge; establish the location and scale.","Slow lateral move across the ridge."),
 ("03 Searchers find the tent","The abandoned tent and equipment on the slope; preserve the distinction between search discovery and reconstruction.","Push toward the tent entrance."),
 ("04 Tracks","Footprints descend toward the forest; show varying footwear only where visually defensible.","Follow the track line downhill."),
 ("05 The bodies","A restrained case-file reconstruction; no graphic imagery and no invented body positioning.","Slow pan across evidence labels."),
 ("06 Investigation","Archival-style document and cautious summary of the original investigation.","Type key phrases; no unsupported exact quotation."),
 ("07 Theories","Evidence board showing competing explanations as hypotheses, not facts.","Connect cards one at a time."),
 ("08 2021 model","Scientific cross-section illustrating the proposed delayed slab-avalanche mechanism.","Diagram draws in; label it as a model."),
 ("09 What it explains","A visual reconstruction of a possible slab movement and its limited explanatory scope.","Hold on the distinction between model and proof."),
 ("10 Still unresolved","Cold mountain and fog; final question remains evidence-led.","Pull back; no long logo preamble.")
]
