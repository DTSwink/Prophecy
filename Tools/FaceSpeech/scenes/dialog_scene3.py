"""Scene-generic copy of dialog_layer3.py (SCENE_CFG=<scene.json>; fight moods ANGRY / FURIOUS / MOCKING added).
Dialogue tracks v3 = v2 (inner-voice listener, variant A picked) + user feedback round 3:
  - continuous head across turn changes (exact last/first poses, overlapping cross-fade, zero-phase smoothing);
  - listening head motion ~2x slower (zero-phase low-pass, amplitude kept);
  - contextual emotion overlay from the script on speaking AND listening faces (slow envelopes).
v2 notes (user feedback on v1: head motion too strong, snap at turn end, demented fast listener smiles,
identical nods, robotic listener).

Speaking: Unreal MetaHuman audio solve of the line (face), head x0.25.
Listening: Unreal audio solve of the listener's INNER VOICE track (murmured reactions placed on the scene timeline):
  head x0.25 + upper face (brows, eyes, cheeks, nose); mouth/jaw are ours: closed, with only a slow, damped echo of the
  inner-voice mood (smile / press / depress, low-passed ~0.8 s, x0.45). No hand-made nods: they come from Unreal.
Turn end: the face eases from its last speaking expression to the listening state over ~2 s (slow start), the head
keeps its last pose and drifts from there. Turn start: 0.3 s blend. Blinks + gaze (+ VOR) as in v1.
usage: python dialog_layer2.py <variant tag> <listen_json_dir> [upper_gain] [mouth_gain]
"""
import json, sys, os, numpy as np
sys.path.insert(0, '/home/claude/face')
from dlscene import (CFG, FPS, LINES, starts, durs, T, NF, tg, info, unreal_at, blink_curve, env, phrase_ends, E, S)

TAG, LDIR = sys.argv[1], sys.argv[2]   # LDIR: Unreal inner-voice solves, <LDIR>/inner_<char>.json
UPPER = float(sys.argv[3]) if len(sys.argv) > 3 else 0.8
MOUTH = float(sys.argv[4]) if len(sys.argv) > 4 else 0.45
HEAD_GAIN = 0.25
rng = np.random.default_rng(11)
UPPER_KEYS = ('brow', 'eyeSquint', 'eyeCheekRaise', 'eyeWiden', 'eyeRelax', 'eyeUpperLid', 'eyeLowerLid', 'noseWrinkle',
              'noseNostril', 'eyeFace')
MOOD_KEYS = ('mouthCornerPull', 'mouthCornerDepress', 'mouthLipsPress', 'mouthDimple')

def load_listen(char):
    if not os.path.exists(f'{LDIR}/inner_{char}.json'): return np.zeros((NF, 3)), {}, {}, {}   # preview: no listener solve yet
    r = json.load(open(f'{LDIR}/inner_{char}.json'))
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

def LR(d):
    o = {}
    for k, v in d.items():
        if k.endswith('_'): o[k[:-1] + 'L'] = v; o[k[:-1] + 'R'] = v
        else: o[k] = v
    return o
PRESET = {
 'HAPPY': LR({'mouthCornerPull_': 1.0, 'eyeCheekRaise_': 0.7, 'eyeSquintInner_': 0.3}),
 'WARM': LR({'mouthCornerPull_': 0.7, 'eyeCheekRaise_': 0.5, 'browRaiseIn_': 0.2}),
 'SKEPTIC': LR({'browDown_': 0.5, 'mouthLipsPress_': 0.3, 'mouthCornerDepress_': 0.2, 'eyeSquintInner_': 0.3}) | {'browRaiseOuterR': 0.45},
 'SURPRISE': LR({'browRaiseIn_': 0.8, 'browRaiseOuter_': 0.8, 'eyeWiden_': 0.5}),
 'OFFENDED': LR({'browDown_': 0.7, 'browLateral_': 0.5, 'mouthLipsPress_': 0.4, 'mouthCornerDepress_': 0.4}),
 'EXASPERATED': LR({'browRaiseIn_': 0.9, 'mouthCornerDepress_': 0.35, 'browLateral_': 0.2}),
 'SMUG': {'mouthCornerPullL': 0.65, 'mouthCornerPullR': 0.3, 'browRaiseOuterL': 0.35, 'eyeSquintInnerL': 0.3, 'eyeSquintInnerR': 0.3,
          'eyeCheekRaiseL': 0.35},
 'THINK': LR({'browDown_': 0.3, 'eyeSquintInner_': 0.35, 'mouthLipsPress_': 0.25}),
 'INDIGNANT': LR({'browRaiseIn_': 0.6, 'browRaiseOuter_': 0.7, 'eyeWiden_': 0.3, 'mouthCornerDepress_': 0.25}),
 # fight moods (Nov 7): anger = brow lowerer + lid tightener + upper-lip raise / nostril flare (FACS AU4, AU7, AU10, AU38),
 # furious adds the upper-lid raiser (AU5, the stare), the snarl and the neck strain of shouting
 # (mouth kept light: the Unreal solves already snarl with mood Anger; more upper-lip raise / stretch read as a grin)
 'ANGRY': LR({'browDown_': 0.85, 'browLateral_': 0.6, 'eyeSquintInner_': 0.35, 'noseWrinkle_': 0.25, 'noseNostrilDilate_': 0.4,
              'mouthCornerDepress_': 0.2, 'mouthLipsTightenU_': 0.1, 'mouthLipsTightenD_': 0.1, 'neckStretch_': 0.2}),
 'FURIOUS': LR({'browDown_': 1.0, 'browLateral_': 0.8, 'eyeWiden_': 0.35, 'eyeSquintInner_': 0.2, 'noseWrinkle_': 0.4,
                'noseNostrilDilate_': 0.6, 'mouthCornerDepress_': 0.3, 'neckStretch_': 0.5, 'neckMastoidContract_': 0.3}),
 'MOCKING': {'mouthCornerPullL': 0.6, 'mouthCornerPullR': 0.15, 'mouthSharpCornerPullL': 0.25, 'browRaiseOuterL': 0.45, 'browDownR': 0.25,
             'eyeSquintInnerL': 0.3, 'eyeSquintInnerR': 0.3, 'eyeCheekRaiseL': 0.35},
}
# (character, line, first word, last word, preset, intensity): the emotion carried by those words, read from the meaning.
# Timing is derived from the speech (see emotion_envelopes): speakers lead their words, listeners react after hearing them.
EMO_W = [tuple(e) for e in CFG['emo']]

import os
EMO_GAIN = float(os.environ.get('EMO_GAIN', '1.6'))   # user: emotions stronger everywhere (approved: 1.6)
# each event is capped at full preset strength; above the approved 1.6 the cap grows with the gain (lab slider up to 2)
EMO_CAP = max(1.0, EMO_GAIN / 1.6)
OUT_SUFFIX = os.environ.get('EMO_SUFFIX', '')

def emotion_envelopes(char):
    """per-control overlay curves for one character, timed on the speech:
    speaker: expression leads the words (onset 0.3 s before the first word, 0.5 s rise), held to the end of the last word,
             then released into the next phrase/pause (0.8-2.0 s, until the next emotion takes over; the last emotion of a
             turn lingers up to 2.5 s into listening);
    listener: reacts after hearing the words (onset 0.4 s after the first word ends, slow 1.0 s rise), holds 0.6 s past the
             last word, releases slowly (1.5-3.0 s) - listening moods diffuse and overlap.
    Then a zero-phase low-pass (0.35 s) blends neighbouring emotions instead of switching."""
    ev = []
    for (c_, ln, w0, w1, pre, inten) in EMO_W:
        if c_ != char: continue
        g = starts[LINES.index(ln)]; ws = info[ln]['words']; spk = info[ln]['spk'] == char
        if spk: on, att, off = g + ws[w0][1] - 0.3, 0.5, g + ws[w1][2]
        else:   on, att, off = g + ws[w0][2] + 0.4, 1.0, g + ws[w1][2] + 0.6
        ev.append([on, att, off, pre, min(EMO_CAP, inten * EMO_GAIN), spk])
    ev.sort()
    O = {}
    for k_, (on, att, off, pre, inten, spk) in enumerate(ev):
        nxt = [e[0] for e in ev[k_ + 1:] if e[0] > off - 0.2]
        gap = (nxt[0] - off + 0.4) if nxt else 9
        rel = float(np.clip(gap, 0.8, 2.0)) if spk else float(np.clip(gap, 1.5, 3.0))
        if spk and not nxt: rel = 2.5
        e_ = env(tg, on + att, max(off, on + att), att, rel)
        for k, v in PRESET[pre].items():
            cur = O.get(k, np.zeros(NF)); add = np.clip(inten * v * e_, 0, 1); O[k] = cur + add - cur * add
    a1 = np.exp(-1 / (FPS * 0.35))
    for k in O:
        y = O[k].copy()
        for rng_ in (range(NF), range(NF - 1, -1, -1)):
            acc = y[next(iter(rng_))]
            for f in rng_: acc = a1 * acc + (1 - a1) * y[f]; y[f] = acc
        O[k] = y
    return O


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
    # ---- listener head slowed ~2x: zero-phase gaussian low-pass, amplitude (std) restored
    L = HEAD_GAIN * lhead
    def gsmooth(x, sig):
        k = np.arange(-int(4 * sig * FPS), int(4 * sig * FPS) + 1) / FPS; g = np.exp(-0.5 * (k / sig) ** 2); g /= g.sum()
        xp = np.pad(x, ((len(k) // 2, len(k) // 2), (0, 0)), mode='edge')
        return np.stack([np.convolve(xp[:, j], g, mode='valid') for j in range(x.shape[1])], 1)
    vel = lambda x: np.sqrt(np.mean(np.diff(x, axis=0) ** 2))
    best = None
    for sig in np.arange(0.05, 0.8, 0.025):
        Ls = gsmooth(L, sig); Ls = (Ls - Ls.mean(0)) * (L.std(0) / (Ls.std(0) + 1e-9)) + L.mean(0)
        ratio = vel(Ls) / vel(L)
        if best is None or abs(ratio - 0.5) < abs(best[1] - 0.5): best = (sig, ratio, Ls)
    L = best[2]; print(char, 'listen head slowed: sigma %.3f s, velocity ratio %.2f' % (best[0], best[1]))
    # ---- per-frame speaking state, extended through listening gaps by the exact last / first speaking pose
    own = [i for i, n in enumerate(LINES) if info[n]['spk'] == char]
    def speak_face_head(t):
        i = int(np.clip(np.searchsorted(starts, t, side='right') - 1, 0, len(LINES) - 1))
        if i in own: return speak_state(i, t - starts[i])
        prev = [j for j in own if j < i]; nxt = [j for j in own if j > i]
        mid = starts[i] + durs[i] / 2
        if prev and (t < mid or not nxt): j = prev[-1]; return speak_state(j, durs[j] - 1e-3)
        j = nxt[0]; return speak_state(j, 0.0)
    # ---- listening weight: up over 1.6 s after our line ends (slow start), down over 0.8 s around our next line start
    sm = lambda x: x * x * x * (x * (6 * x - 15) + 10)
    wl = np.zeros(NF)
    for i, n in enumerate(LINES):
        if info[n]['spk'] == char: continue
        a_, b_ = starts[i], starts[i] + durs[i]
        up = sm(np.clip((tg - a_) / 1.6, 0, 1)) if i > 0 else np.ones(NF) * (tg >= a_)
        dn = sm(np.clip((b_ + 0.35 - tg) / 0.8, 0, 1)) if i + 1 < len(LINES) else np.ones(NF)
        wl = np.maximum(wl, np.where((tg >= a_) & (tg < b_ + 0.35), up * dn, 0))
    for f, t in enumerate(tg):
        rs, hs = speak_face_head(t); rl, _ = listen_state(f); w = wl[f]
        raw[f] = {k: (1 - w) * rs.get(k, 0) + w * rl.get(k, 0) for k in set(rs) | set(rl)}
        head[f] = (1 - w) * hs + w * L[f]
    # zero-phase smoothing of the composed head (removes kinks at blend edges, keeps the speaking motion)
    a1 = np.exp(-1 / (FPS * 0.06))
    for _ in range(2):
        for rng_ in (range(NF), range(NF - 1, -1, -1)):
            acc = head[next(iter(rng_))].copy()
            for f in rng_: acc = a1 * acc + (1 - a1) * head[f]; head[f] = acc
    # ---- contextual emotion overlay (speech-timed envelopes, soft-OR on top of the face)
    O = emotion_envelopes(char)
    for k, y in O.items():
        for f in np.nonzero(y > 1e-3)[0]:
            a0 = raw[f].get(E(k), 0); b0 = float(min(1.0, y[f])); raw[f][E(k)] = a0 + b0 - a0 * b0
    # fight face (CFG 'fx': [char, t, kind]): effort = jaw open + bared teeth + brows down for the punch; hit = eyes shut,
    # grimace; soft-OR on top like the emotions (the Unreal solves don't cover these silent / non-verbal moments)
    FXC = {'effort': ({'jawOpen': 0.35, 'mouthStretchL': 0.45, 'mouthStretchR': 0.45, 'mouthUpperLipRaiseL': 0.4, 'mouthUpperLipRaiseR': 0.4,
                       'browDownL': 0.8, 'browDownR': 0.8, 'eyeSquintInnerL': 0.6, 'eyeSquintInnerR': 0.6, 'neckStretchL': 0.6, 'neckStretchR': 0.6}, 0.06, 0.18, 0.35),
           'hit': ({'jawOpen': 0.2, 'mouthStretchL': 0.6, 'mouthStretchR': 0.3, 'mouthCornerDepressL': 0.4, 'mouthCornerDepressR': 0.4,
                    'browDownL': 0.7, 'browDownR': 0.7, 'browRaiseInL': 0.5, 'browRaiseInR': 0.5, 'noseWrinkleL': 0.5, 'noseWrinkleR': 0.5}, 0.04, 0.35, 0.8)}
    for (c_, t0, kind) in CFG.get('fx', []):
        if c_ != char: continue
        ctrl, att, hold, rel = FXC[kind]; e_ = env(tg, t0, t0 + hold, att, rel)
        for k, v in ctrl.items():
            for f in np.nonzero(e_ > 1e-3)[0]:
                a0 = raw[f].get(E(k), 0); b0 = float(v * e_[f]); raw[f][E(k)] = a0 + b0 - a0 * b0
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
    for (c_, t0, kind) in CFG.get('fx', []):   # eyes shut on the hit (a long blink starting at the contact)
        if c_ == char and kind == 'hit': bl = np.maximum(bl, blink_curve(tg, t0 - 0.02, True))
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
json.dump(dict(fps=FPS, T=T, starts=starts.tolist(), lines=LINES, chars=out), open(S + f'dialog_tracks_{TAG}{OUT_SUFFIX}.json', 'w'))
print('frames', NF)
