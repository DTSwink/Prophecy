"""Headless (scratch project SpeechMHA): MetaHuman audio-driven solve of the listeners' inner-voice tracks.
Reads listen/jobs.json [{name, wav, mood, mood_intensity}], writes listen/out/<name>.json (exported anim curves)."""
import unreal, json, os, sys, traceback
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # .../SpeechMHA
L = os.path.join(ROOT, 'listen'); OUT = os.path.join(L, 'out'); os.makedirs(OUT, exist_ok=True)
log = lambda *a: unreal.log('[SPEECHMHA] ' + ' '.join(str(x) for x in a))
sys.path.append(r'C:/Program Files/Epic Games/UE_5.7/Engine/Plugins/MetaHuman/MetaHumanAnimator/Content/Python')
sys.path.append(ROOT)
from process_audio_performance import create_performance_asset
from process_performance import process_shot
import importlib.util
spec = importlib.util.spec_from_file_location('mha_audio_mod', os.path.join(ROOT, 'mha_audio_lib.py')); M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)

jobs = json.load(open(os.path.join(L, 'jobs.json')))
skels = M.find_face_skeleton()
for j in jobs:
    name = j['name']; dst = os.path.join(OUT, name + '.json')
    if os.path.exists(dst):
        try: json.load(open(dst)); log('skip done', name); continue
        except Exception: pass
    try:
        t = unreal.AssetImportTask(); t.filename = os.path.join(L, j['wav']); t.destination_path = '/Game/MHA/Listen'
        t.automated = True; t.replace_existing = True; t.save = True
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
        wave = '/Game/MHA/Listen/' + os.path.splitext(os.path.basename(j['wav']))[0]
        perf = create_performance_asset(wave, '/Game/MHA/ListenPerf', asset_name='PERF_' + name, mood=j.get('mood', 'Auto'),
                                        mood_intensity=float(j.get('mood_intensity', 1.0)), process_mask='FullFace', head_movement_mode='ControlRig')
        props = [p for p in dir(perf) if 'blink' in p.lower()]
        so = perf.get_editor_property('audio_driven_animation_solve_overrides')
        props += ['overrides.' + p for p in dir(so) if 'blink' in p.lower()]
        log('blink props', props)
        for p in props:
            try:
                if p.startswith('overrides.'):
                    so.set_editor_property(p.split('.', 1)[1], True); perf.set_editor_property('audio_driven_animation_solve_overrides', so)
                else: perf.set_editor_property(p, True)
                log('set', p)
            except Exception as e: log('could not set', p, e)
        try: perf.set_editor_property('skip_diagnostics', True)
        except Exception: pass
        process_shot(perf)
        n = perf.get_number_of_processed_frames(); log(name, 'processed', perf.contains_animation_data(), n)
        rec = M.dump_perf(perf, name, skels); rec['processed_frames'] = n; rec['job'] = j
        json.dump(rec, open(dst, 'w'))
    except Exception:
        log(name, 'FAILED', traceback.format_exc())
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
log('DONE')
