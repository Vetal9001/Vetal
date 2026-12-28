#!/usr/bin/env python3
"""Validate a NOCT asset manifest against minimum character/rig acceptance gates."""
import json, sys
from pathlib import Path

REQUIRED_BONES={
 "root","pelvis","spine_01","spine_02","spine_03","chest","neck","head","jaw",
 "clavicle.L","upper_arm.L","forearm.L","wrist.L","palm.L",
 "clavicle.R","upper_arm.R","forearm.R","wrist.R","palm.R",
 "thigh.L","shin.L","ankle.L","ball.L","toe.L",
 "thigh.R","shin.R","ankle.R","ball.R","toe.R",
 "tail_01","tail_02","tail_03","tail_04"
}
for side in ("L","R"):
    for finger in ("thumb","index","middle","ring","little"):
        REQUIRED_BONES.add(f"{finger}_01.{side}")
        if finger!="thumb":
            REQUIRED_BONES.update({f"{finger}_02.{side}",f"{finger}_03.{side}"})
        else: REQUIRED_BONES.add(f"{finger}_02.{side}")
REQUIRED_VISEMES={"REST","MBP","FV","AA","EE","IH","OH","OO","TH","L","WQ","CHSH"}
REQUIRED_CLIPS={"idle_breathing","walk_stop_turn","inspect_pickup","point_evidence",
 "beads_manipulation","phoneme_rich_speech","sit_stand_crouch","reach_grasp_release"}

def validate(m):
    errors=[]
    if m.get("character_id")!="NOCT": errors.append("character_id must be NOCT")
    if m.get("canon_version")!="T1-VELVET_T2-PLUSH": errors.append("wrong or missing canon version")
    if m.get("owner_approved") is not True: errors.append("owner_approved must be true")
    if not m.get("source_mesh_sha256"): errors.append("source mesh hash missing")
    if not m.get("texture_manifest_sha256"): errors.append("texture manifest hash missing")
    bones=set(m.get("bones",[]))
    missing=sorted(REQUIRED_BONES-bones)
    if missing: errors.append("missing required bones: "+", ".join(missing))
    vis=set(m.get("visemes",[]))
    if REQUIRED_VISEMES-vis: errors.append("missing visemes: "+", ".join(sorted(REQUIRED_VISEMES-vis)))
    clips=set(m.get("performance_clips",[]))
    if REQUIRED_CLIPS-clips: errors.append("missing performance clips: "+", ".join(sorted(REQUIRED_CLIPS-clips)))
    for field in ("hands_independent_digits","jaw_and_lips_deform","foot_contact_tested","prop_contact_tested","character_qc_pass"):
        if m.get(field) is not True: errors.append(field+" must be true")
    return errors

def main():
    if len(sys.argv)!=2: raise SystemExit("usage: validate_asset.py asset.json")
    errors=validate(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
    print(json.dumps({"status":"BLOCKED" if errors else "PASS","errors":errors},indent=2))
    raise SystemExit(1 if errors else 0)
if __name__=="__main__": main()
