#!/bin/bash
# after the Unreal solves are staged into unreal/: tracks at 5 emotion gains -> bake (2 cores) -> pack -> script -> lab build
set -e
cd /home/claude/face; SD=scenes/fight_goat; export SCENE_CFG=$SD/scene.json
python3 mha_frames_scene.py $SD/unreal $SD/mha_frames.json | tail -2
for g in 0 0.6 1.0 1.6 2.0; do EMO_GAIN=$g EMO_SUFFIX=_g$g python3 dialog_scene3.py F $SD/unreal | tail -2; done
python3 bake_scene.py base $SD F
python3 bake_scene.py level $SD F 0 > $SD/lv0.log 2>&1 & 
python3 bake_scene.py level $SD F 2.0 > $SD/lv2.log 2>&1; wait
python3 bake_scene.py level $SD F 0.6 > $SD/lv06.log 2>&1 &
python3 bake_scene.py level $SD F 1.0 > $SD/lv1.log 2>&1; wait
grep -h "max err" $SD/lv*.log
python3 bake_scene.py pack $SD F 0 0.6 1.0 1.6 2.0
python3 export_lab_script_scene.py $SD/script.json
rm -rf $SD/lab; scenes/build_lab_scene.sh $SD F $SD/lab
ls -la $SD/lab/data
