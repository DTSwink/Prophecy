#!/bin/bash
# usage: build_lab_scene.sh <scene dir> <tag> <out dir>   (cloud bpy 5.1.2; inputs staged from the laptop, see FaceJournal WORKFLOW)
SD=$1; TAG=$2; OUT=$3; U=/mnt/user-data/uploads
mkdir -p $OUT
python3 /mnt/user-data/outputs/dialoguelab/build/lab_build.py -- "$U/Prophecy/Saved/BossUEFNCompatible/20260908_Stitched/SKM_Boss_UEFN_Fitted.fbx" "$U/Prophecy/Saved/BlenderExchange/Anim_Idle.fbx" \
  "$SD/dialog_$TAG.npz" "$SD/scene_meta.json" "$OUT" "$SD/dialog_levels_$TAG.npz" \
  --poses "$U/misc/speech poses.fbx" --poses-skip 4 --poses2 "$U/misc/angry poses.fbx" \
  --clip Sit "$U/Prophecy/Saved/ClaudeJobs/xfer/sitting.fbx" --clip Walk "$U/Prophecy/Saved/ClaudeJobs/xfer/M_Neutral_Walk_Loop_F.FBX" \
  --clip HookR "$U/Prophecy/Saved/ClaudeJobs/xfer/hookR.fbx" --clip JabL "$U/Prophecy/Saved/ClaudeJobs/xfer/jabL.fbx" > $OUT/build.log 2>&1
grep -E "^POSES|^CLIP|LAB BUILD|Error|Traceback" $OUT/build.log
