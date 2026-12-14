"""Headless: import the mockup wavs, run MetaHuman audio-driven animation on each, dump per-frame face controls to JSON.
Runs inside the scratch project SpeechMHA (never the Prophecy project)."""
import unreal, json, os, glob, traceback
ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, 'out'); os.makedirs(OUT, exist_ok=True)
log = lambda *a: unreal.log('[SPEECHMHA] ' + ' '.join(str(x) for x in a))

def import_wavs():
    tasks = []
    for w in sorted(glob.glob(os.path.join(ROOT, 'audio', '*.wav'))):
        t = unreal.AssetImportTask(); t.filename = w; t.destination_path = '/Game/MHA/Audio'; t.automated = True; t.replace_existing = True; t.save = True
        tasks.append(t)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    return ['/Game/MHA/Audio/' + os.path.splitext(os.path.basename(t.filename))[0] for t in tasks]

def find_face_skeleton():
    if unreal.EditorAssetLibrary.does_asset_exist('/Game/MetaHumans/Common/Face/Face_Archetype_Skeleton'):
        return ['/Game/MetaHumans/Common/Face/Face_Archetype_Skeleton']
    ar = unreal.AssetRegistryHelpers.get_asset_registry()
    flt = unreal.ARFilter(class_paths=[unreal.TopLevelAssetPath('/Script/Engine', 'Skeleton')], recursive_paths=True)
    cands = [str(a.package_name) for a in ar.get_assets(flt) if 'face' in str(a.asset_name).lower()]
    log('face skeleton candidates', cands)
    return cands

def dump_perf(perf, name, skel_paths):
    rec = {'name': name}
    for prop in ('animation_data', 'start_frame_to_process', 'end_frame_to_process'):
        try:
            v = perf.get_editor_property(prop); rec[prop + '_type'] = str(type(v))
            if prop == 'animation_data':
                frames = []
                for f in v:
                    try: frames.append({k: float(x) for k, x in f.get_editor_property('animation_data').items()})
                    except Exception as e: frames.append({'_err': str(e)})
                rec['frames'] = frames
            else: rec[prop] = int(v.value) if hasattr(v, 'value') else str(v)
        except Exception as e: rec[prop + '_err'] = str(e)
    for sp in skel_paths:   # export an anim sequence and read its curves as a second route
        try:
            s = unreal.MetaHumanPerformanceExportAnimationSettings(); s.show_export_dialog = False
            s.package_path = '/Game/MHA/Anim'; s.asset_name = 'AS_' + name
            s.target_skeleton_or_skeletal_mesh = unreal.load_asset(sp); s.enable_head_movement = True
            s.export_range = unreal.PerformanceExportRange.PROCESSING_RANGE
            seq = unreal.MetaHumanPerformanceExportUtils.export_animation_sequence(perf, s)
            if not seq: rec['export_err_' + sp] = 'None'; continue
            curves = {}
            for cn in unreal.AnimationLibrary.get_animation_curve_names(seq, unreal.RawCurveTrackTypes.RCT_FLOAT):
                times, vals = unreal.AnimationLibrary.get_float_keys(seq, cn)
                curves[str(cn)] = [list(map(float, times)), list(map(float, vals))]
            rec['export_skeleton'] = sp; rec['curves'] = curves
            rec['seq_length'] = float(unreal.AnimationLibrary.get_sequence_length(seq)) if hasattr(unreal.AnimationLibrary, 'get_sequence_length') else None
            break
        except Exception as e: rec['export_err_' + sp] = traceback.format_exc()[-600:]
    return rec

def main():
    import sys; sys.path.append(r'C:/Program Files/Epic Games/UE_5.7/Engine/Plugins/MetaHuman/MetaHumanAnimator/Content/Python')
    from process_audio_performance import create_performance_asset
    from process_performance import process_shot
    existing = ['/Game/MHA/Audio/' + os.path.splitext(os.path.basename(w))[0] for w in sorted(glob.glob(os.path.join(ROOT, 'audio', '*.wav')))]
    have = []
    for w in existing:
        try: have.append(unreal.load_asset(w) is not None)
        except Exception: have.append(False)
    log('existing audio assets', have)
    waves = existing if all(have) else import_wavs()
    log('waves', waves)
    log('perf methods', [m for m in dir(unreal.MetaHumanPerformance) if not m.startswith('_')][:200])
    skels = find_face_skeleton()
    summary = []
    for w in waves:
        name = w.split('/')[-1]
        try:
            json.load(open(os.path.join(OUT, name + '.json'))); unreal.log('[SPEECHMHA] skip done ' + name); continue
        except Exception: pass  # missing or corrupt (line 4 came back as zeros after the freeze) -> redo
        try:
            perf = create_performance_asset(w, '/Game/MHA/Perf', asset_name='PERF_' + name, mood='Auto', mood_intensity=1.0,
                                            process_mask='FullFace', head_movement_mode='ControlRig')
            try: perf.set_editor_property('skip_diagnostics', True)
            except Exception: pass
            process_shot(perf)
            ok = perf.contains_animation_data(); n = perf.get_number_of_processed_frames()
            log(name, 'processed', ok, n)
            rec = dump_perf(perf, name, skels); rec['processed_frames'] = n
            try: unreal.EditorAssetLibrary.save_loaded_asset(perf)
            except Exception: pass
            json.dump(rec, open(os.path.join(OUT, name + '.json'), 'w'))
            summary.append((name, ok, n, len(rec.get('frames', [])), len(rec.get('curves', {}))))
        except Exception:
            log(name, 'FAILED', traceback.format_exc()); summary.append((name, 'FAILED'))
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    log('SUMMARY', summary)

main()
