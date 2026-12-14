# New dialogue scenes for the Dialogue Lab (cloud pipeline, Nov 7) - the goat scene is the worked example

Scripts live in the cloud at /home/claude/face (paths inside are cloud paths); this folder is the backup.
1. Batch JSON (Tools/Speech/batches/<scene>.json): English + Occitan, `[heavy southern French accent]` + emotion tag per line,
   eleven_v4 seed 1234. Laptop job: el_generate.py. Cloud: Whisper LID (accent_lid.py); lines under French 0.90 ->
   ladder (L1 -o spelling 2 seeds, L2 mute -e) with el_accent.py; pick the best take per line.
2. Final takes -> scene audio dir (NN_Sx.mp3 + json with 'alignment'); scene config `<scene>_scene.json`
   {audio_dir, lines, male, mha_frames, emo [[char, line, w0, w1, preset, intensity]], tail (s of silence at the end), fx}.
3. Listener inner voice batch (English murmurs placed on the other's words) -> el_generate -> assemble_inner_scene.py (2 wavs).
4. Unreal (laptop, scratch project Saved/SpeechMHA): wavs (16 kHz) + scenes/<scene>/jobs.json + scenes/current.txt ->
   scenes/mha_scene.py (UnrealEditor-Cmd -run=pythonscript, Idle priority). ~8 min per line, ~30 min per 51 s inner track.
5. Cloud: finish.sh = mha_frames_scene.py -> dialog_scene3.py at gains 0/0.6/1/1.6/2 -> bake_scene.py base/level/pack
   (numpy RigLogic, ~12 min per gain on one core, K capped at 80) -> export_lab_script_scene.py -> build_lab_scene.sh (bpy).
6. Lab: data/scenes/<scene>/{boss.glb, scene.bin, scene.json, script.json}, assets/audio/<scene>/, entry in data/scenes.json.
