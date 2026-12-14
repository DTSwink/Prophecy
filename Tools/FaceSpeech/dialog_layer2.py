"""Dialogue tracks v2 (user feedback on v1: head motion too strong, snap at turn end, demented fast listener smiles,
identical nods, robotic listener).

Speaking: Unreal MetaHuman audio solve of the line (face), head x0.25.
Listening: Unreal audio solve of the listener's INNER VOICE track (murmured reactions placed on the scene timeline):
  head x0.25 + upper face (brows, eyes, cheeks, nose); mouth/jaw are ours: closed, with only a slow, damped echo of the
  inner-voice mood (smile / press / depress, low-passed ~0.8 s, x0.45). No hand-made nods: they come from Unreal.
Turn end: the face eases from its last speaking expression to the listening state over ~2 s (slow start), the head
keeps its last pose and drifts from there. Turn start: 0.3 s blend. Blinks + gaze (+ VOR) as in v1.
usage: python dialog_layer2.py <variant tag> <listen_json_dir> [upper_gain] [mouth_gain]
"""
import json, sys, numpy as np
sys.path.insert(0, '/home/claude/face')
import dialog_layer as d1
from dialog_layer import (FPS, LINES, starts, durs, T, NF, tg, info, unreal_at, blink_curve, env, phrase_ends, E, S)

TAG, LDIR = sys.argv[1], sys.argv[2]
UPPER = float(sys.argv[3]) if len(sys.argv) > 3 else 0.8
MOUTH = float(sys.argv[4]) if len(sys.argv) > 4 else 0.45
HEAD_GAIN = 0.25
rng = np.random.default_rng(11)
UPPER_KEYS = ('brow', 'eyeSquint', 'eyeCheekRaise', 'eyeWiden', 'eyeRelax', 'eyeUpperLid', 'eyeLowerLid', 'noseWrinkle',
              'noseNostril', 'eyeFace')
MOOD_KEYS = ('mouthCornerPull', 'mouthCornerDepress', 'mouthLipsPress', 'mouthDimple')

def load_listen(char):
    r = json.load(open(f'{LDIR}/{TAG}_{char}.json'))
    n = int(r['processed_frames']); t = np.arange(n) / 30.0; cur = {}
    for k, (kt, kv) in r['curves'].items():
        if len(kv) <= 2 and (not len(kv) or np.ptp(kv) == 0): continue
        cur[k] = np.interp(tg, t[:len(t)], np.interp(t, kt, kv) if len(kt) else np.zeros(n))
    head = np.stack([-cur.get('HeadYaw', np.zeros(NF)), cur.get('HeadPitch', np.zeros(NF)), cur.get('HeadRoll', np.zeros(NF))], 1)
    up = {k.replace('CTRL_expressions_', ''): v for k, v in cur.items() if k.startswith('CTRL_expressions_')
          and any(k[len('CTRL_expressions_'):].startswith(p) for p in UPPER_KEYS)}
    mood = {}
    for k, v in cur.items():
        kk = k.replace('CTRL_expressions_', '')
        if any(kk.startswith(p) for p in MOOD_KEYS):
            a = np.exp(-1 / (FPS * 0.8)); y = np.zeros_like(v); acc = 0.0       # one-pole low-pass, both directions
            for i_, x in enumerate(v): acc = a * acc + (1 - a) * x; y[i_] = acc
            acc = 0.0
            for i_ in range(len(y) - 1, -1, -1): acc = a * acc + (1 - a) * y[i_]; y[i_] = acc
            mood[kk] = y
    blinks_u = {k: v for k, v in cur.items() if 'eyeBlink' in k}
    return head, up, mood, blinks_u

def track(char):
    lhead, lup, lmood, lbl = load_listen(char)
    raw = [dict() for _ in range(NF)]; head = np.zeros((NF, 3)); gaze = np.zeros((NF, 2))
    seg = np.searchsorted(starts, tg, side='right') - 1
    def listen_state(f):
        r = {E(k): UPPER * float(v[f]) for k, v in lup.items() if abs(v[f]) > 1e-4}
        for k, v in lmood.items(): r[E(k)] = max(r.get(E(k), 0), MOUTH * float(v[f]))
        return r, HEAD_GAIN * lhead[f]
    def speak_state(i, tl):
        r, h = unreal_at(LINES[i], np.clip(tl, 0, durs[i] - 1e-3)); return r, HEAD_GAIN * h
    def end_hold(i):
        """last speaking expression of line i (mean of its last 0.25 s) + last head pose"""
        ts = np.arange(max(durs[i] - 0.25, 0), durs[i], 1 / FPS); rs, hs = zip(*[speak_state(i, x) for x in ts])
        keys = set().union(*rs); return {k: float(np.mean([r.get(k, 0) for r in rs])) for k in keys}, np.mean(hs, 0)
    holds = {i: end_hold(i) for i, n in enumerate(LINES) if info[n]['spk'] == char}
    RELEASE, ATTACK = 2.0, 0.3
    for f, t in enumerate(tg):
        i = int(np.clip(seg[f], 0, len(LINES) - 1)); tl = t - starts[i]
        if info[LINES[i]]['spk'] == char:
            r, h = speak_state(i, tl)
            # turn start: blend in from the listening state over the first 0.3 s
            if tl < ATTACK and i > 0:
                w = tl / ATTACK; w = w * w * (3 - 2 * w); r0, h0 = listen_state(f)
                r = {k: w * r.get(k, 0) + (1 - w) * r0.get(k, 0) for k in set(r) | set(r0)}; h = w * h + (1 - w) * h0
        else:
            r, h = listen_state(f)
            # turn end inertia: the previous line was ours -> ease out of its last expression and head pose
            if i > 0 and info[LINES[i - 1]]['spk'] == char and tl < RELEASE:
                x = tl / RELEASE; w = x * x * x * (x * (6 * x - 15) + 10)       # smootherstep: slow start, slow end
                hr, hh = holds[i - 1]
                r = {k: w * r.get(k, 0) + (1 - w) * hr.get(k, 0) for k in set(r) | set(hr)}
                h = w * h + (1 - w) * hh
        raw[f] = r; head[f] = h
    # speaker gaze aversion at turn start (Kendon), as in v1
    blinks = []
    for i, n in enumerate(LINES):
        if info[n]['spk'] != char: continue
        w0 = info[n]['words'][0][1]; g0 = starts[i] + max(w0 - 0.15, 0.05)
        length = min(0.9, 0.35 * durs[i]); away = rng.uniform(8, 11)
        e_ = env(tg, g0 + 0.06, g0 + length, 0.06, 0.09)
        gaze[:, 0] += e_ * (-away * 0.8); gaze[:, 1] += e_ * (away * 0.5)
        if rng.random() < 0.6: blinks.append((g0 - 0.02, False))
    for i, n in enumerate(LINES):
        for (e, final, gap) in phrase_ends(n):
            g = starts[i] + e
            if info[n]['spk'] == char:
                if gap >= 0.15 or final: blinks.append((g + rng.uniform(0.0, 0.08), False))
            elif final and rng.random() < 0.75: blinks.append((g + rng.uniform(0.0, 0.06), rng.random() < 0.3))
    hv = np.abs(np.gradient(head[:, 0], 1 / FPS)) + np.abs(np.gradient(head[:, 1], 1 / FPS))
    for f in np.where((hv[1:] > 12) & (hv[:-1] <= 12))[0]: blinks.append((tg[f], False))
    blinks.sort(); kept = []
    for b in blinks:
        if not kept or b[0] - kept[-1][0] >= 1.1: kept.append(b)
        elif b[1] and not kept[-1][1]: kept[-1] = b
    filled = list(kept); edges = [0.0] + [b[0] for b in kept] + [T]
    for a, b in zip(edges[:-1], edges[1:]):
        x = a + rng.uniform(2.6, 4.0)
        while x < b - 1.2: filled.append((x, False)); x += rng.uniform(2.8, 4.5)
    filled.sort(); bl = np.zeros(NF)
    for (t0, lg) in filled: bl = np.maximum(bl, blink_curve(tg, t0, lg))
    base_l = 12.0 if char == 'S1' else -12.0
    eye_l = base_l - head[:, 0] + gaze[:, 0] * (1 if char == 'S1' else -1); eye_d = head[:, 1] + gaze[:, 1]
    for f in range(NF):
        r = raw[f]
        for k in list(r):
            if 'eyeBlink' in k or 'eyeLook' in k: r.pop(k)
        r[E('eyeBlinkL')] = bl[f]; r[E('eyeBlinkR')] = bl[f]
        for s_ in 'LR':
            r[E('eyeLookLeft' + s_)] = max(eye_l[f], 0) / 40; r[E('eyeLookRight' + s_)] = max(-eye_l[f], 0) / 40
            r[E('eyeLookDown' + s_)] = max(eye_d[f], 0) / 38; r[E('eyeLookUp' + s_)] = max(-eye_d[f], 0) / 30
        raw[f] = {k: float(v) for k, v in r.items() if abs(v) > 1e-4}
    print(TAG, char, 'blinks %.1f/min' % (len(filled) / T * 60), 'head range deg', np.ptp(head, 0).round(1),
          'unreal listener blinks present:', bool(lbl))
    return raw, head

out = {}
for c in ('S1', 'S2'):
    raw, head = track(c); out[c] = dict(raw=raw, head=head.tolist())
json.dump(dict(fps=FPS, T=T, starts=starts.tolist(), lines=LINES, chars=out), open(S + f'dialog_tracks_{TAG}.json', 'w'))
print('frames', NF)
