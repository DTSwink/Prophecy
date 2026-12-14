# MiniLab hit comparison (lab/robotics): records your testNN setup for 20 s of game time, every game tick, for every
# ProphecyAgent: the NN pose shown (visible), the physical bodies (pose, linear / angular velocity) and the hit
# bookkeeping variables and the held sword's pose, then ends Play and writes capture.json next to this file. Read only: it changes no setting,
# Blueprint or asset. Run it with no Play session open:  py "<this file>"
import unreal, pathlib, json, time, traceback
o = pathlib.Path(unreal.Paths.project_dir()) / 'Saved/Diagnostics/HitCompare20261111'
ed = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem); le = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
assert not ed.get_game_world(), 'Stop Play first: the capture starts its own Play session'
TICKS = 1200
BONES = ['pelvis', 'spine_01', 'spine_02', 'spine_03', 'spine_04', 'spine_05', 'neck_01', 'neck_02', 'head', 'clavicle_l', 'upperarm_l', 'lowerarm_l', 'hand_l',
         'clavicle_r', 'upperarm_r', 'lowerarm_r', 'hand_r', 'thigh_l', 'calf_l', 'foot_l', 'thigh_r', 'calf_r', 'foot_r']
VARS = ['absolute tick debug', 'last attack #', 'attack diff velocity', 'victim body', 'aggressor body', "attacker's attack"]
s = dict(world=None, actors=[], last=None, rows=[], start=time.monotonic(), err=None)
def tr(t):
    p = t.translation; q = t.rotation
    return [round(p.x, 3), round(p.y, 3), round(p.z, 3), round(q.x, 6), round(q.y, 6), round(q.z, 6), round(q.w, 6)]
def v3(v): return [round(v.x, 3), round(v.y, 3), round(v.z, 3)]
def var(x, k):
    try:
        v = x.get_editor_property(k)
        return v3(v) if isinstance(v, unreal.Vector) else str(v) if isinstance(v, unreal.Name) else v if isinstance(v, (int, float, bool, str)) else str(v)
    except Exception: return None
# Nov 11 (local session): each row also records the engine frame (`frame`, GFrameCounter), the number the editor log
# stamps on every line ("[date][frame]"), so the Blueprint's Event Hit prints in Saved/Logs (`<aggressor>-><victim>`,
# `head twisted`, ...) can be matched to ticks (tools/unreal/hitcompare_logs.py). Python cannot bind the agents' hit
# delegates in this editor (add_callable fails on them).
def finish(reason):
    unreal.unregister_slate_post_tick_callback(s['cb'])
    (o / 'capture.json').write_text(json.dumps(dict(reason=reason, error=s['err'], bones=BONES, rows=s['rows']), separators=(',', ':')), encoding='utf-8')
    if s['world'] and ed.get_game_world() == s['world']: le.editor_request_end_play()
    print('HIT_COMPARE_DONE', reason, len(s['rows']))
def tick(_):
    try:
        if time.monotonic() - s['start'] > 600: return finish('timeout')
        w = ed.get_game_world()
        if not w:
            if s['world']: return finish('world ended')
            return
        s['world'] = w
        if not s['actors']: s['actors'] = sorted(unreal.GameplayStatics.get_all_actors_of_class(w, unreal.ProphecyAgent), key=lambda x: x.get_name())
        if not s['actors']: return
        n = var(s['actors'][0], 'absolute tick debug')
        if n is None: n = round(unreal.GameplayStatics.get_time_seconds(w) * 60)
        if n == s['last']: return
        s['last'] = n
        row = dict(tick=n, dt=unreal.GameplayStatics.get_world_delta_seconds(w), frame=unreal.SystemLibrary.get_frame_count(), agents={})
        for x in s['actors']:
            a = dict(vars={k: var(x, k) for k in VARS}, visible={}, physical={})
            try:
                names, future, visible, alpha = x.read_nn_future_world_pose()
                a['visible'] = {str(b): tr(t) for b, t in zip(names, visible) if str(b) in BONES}
            except Exception as e: a['visibleError'] = str(e)
            for bone in BONES:
                try:
                    st = x.get_physical_body_state(bone)
                    if st:
                        bt, bv, bw, sim = st
                        a['physical'][bone] = tr(bt) + v3(bv) + v3(bw) + [bool(sim)]
                except Exception as e: a['physicalError'] = str(e)
            try:  # the held sword: its body (pose, velocities) and its actor's root (Nov 11: where the blade points vs hand_r)
                st = x.get_physical_body_state('sword')
                if st:
                    bt, bv, bw, sim = st; a['sword'] = tr(bt) + v3(bv) + v3(bw) + [bool(sim)]
                sw = x.get_held_sword()
                if sw: a['swordActor'] = tr(sw.get_actor_transform())
            except Exception as e: a['swordError'] = str(e)
            row['agents'][x.get_name()] = a
        s['rows'].append(row)
        if len(s['rows']) >= TICKS: return finish('captured')
    except Exception:
        s['err'] = traceback.format_exc(); return finish('error')
s['cb'] = unreal.register_slate_post_tick_callback(tick); le.editor_request_begin_play(); print('HIT_COMPARE_STARTED')
