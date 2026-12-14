# FaceSpeech pipeline (backup of the cloud-side scripts, Nov 5 2026)

Speech -> MetaHuman face animation -> Boss head (no face rig in game: deltas baked offline), rendered in Blender.
Full history and settings: FaceJournal.md. Most scripts were written for the cloud machine: paths like
/home/claude/face/... and the scratchpad must be adjusted to run them elsewhere.

Order used for the chosen result (video with sound: Saved/SpeechMHA/final/Dialog_A_v3_stronger_emotions.mp4, tag A5):
1. Speech lines: Saved/Speech/ab_apples_occ_fv_tag/v4 (ElevenLabs, Tools/Speech).
2. Unreal MetaHuman audio-driven solve (scratch project Saved/SpeechMHA, headless, gentle settings):
   unreal/mha_audio.py (speaking lines -> out/occ_*.json), jobs/speech029_mha_gentle.ps1.
3. Listener inner voice: Saved/SpeechMHA/listen/listen_inner_A.json -> ElevenLabs (jobs/speech046_inner_voice.ps1)
   -> assemble_inner.py (one full-scene wav per listener) -> unreal/mha_listen.py (+ mha_audio_lib.py),
   jobs/speech047_mha_listen.ps1 -> listen/out/A_S1.json, A_S2.json.
4. mha_to_frames.py -> mha_frames.json (speaking curves as raw controls).
5. dialog_layer3.py A <listen out dir> -> dialog_tracks_A5.json: speaking (Unreal) / listening (Unreal inner voice:
   head + upper face; our slow mouth), head x0.25 + continuous turn changes, listening head 2x slower, blinks, gaze/VOR,
   script emotions (PRESET / EMO_W, EMO_GAIN 1.6) timed on the speech. Uses dialog_layer.py helpers.
6. bake_dialog.py A5 -> dialog_A5.npz (Ada.dna RigLogic in numpy: rl.py in Tools/FaceExpressions, anim_bake.py,
   anim_mapweights.py for wrinkle/colour map weights; PCA-compressed vertex deltas).
7. blender/render_dialog.py (Blender 5.1 on the laptop GPU, Eevee) via jobs/render_A5.ps1; audio muxed with ffmpeg.

Data needed (not in this folder, regenerable): ada_head_lod0.npz, ada_m26-32.npz, ada_gui2raw.npz, ada_animmaps.npz,
corr.npz, align.npz, lod_sampler.pkl (from Epic's MetaHuman DNA Calibration repo, Ada.dna, and the Boss FBX via
Tools/FaceExpressions scripts). Textures/masks for the render are in Saved/SpeechMHA/blender/tex and maskpack.
Older/side tools: compare_render.py, anim_render(_wb).py, a2f_to_frames.py + unreal/a2f_run.py (NVIDIA Audio2Face test,
dropped), wr_analyze.py.
