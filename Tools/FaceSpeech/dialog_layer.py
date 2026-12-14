"""Two-character dialogue face tracks for the apple-scene mockup.

Speaking turns: Unreal MetaHuman audio-driven curves (face + head), plus blinks and speaker gaze.
Listening turns: a precomputed listener layer timed on the speaker's words and prosody:
  - nods at phrase ends with low/falling pitch (Ward & Tsukahara 2000), 3-5 deg, 1-2 cycles (Kinematic nod data,
    arXiv 2607.12329: mean range ~4 deg, 51% single / 33% double), no nods while the listener disagrees;
  - blinks near the speaker's phrase ends (Homke et al. 2017: median ~20 ms after the end of a unit), long blinks with
    nods, gaze-evoked blinks with gaze shifts / fast head turns (Evinger 1994), asymmetric fast-close slow-open full
    blinks ~0.3 s (Trutoiu et al., Disney);
  - delayed, damped smile mimicry of the speaker (~0.4 s, Dimberg); authored reactions keyed to words by meaning;
  - gaze held on the speaker with vestibulo-ocular compensation of head motion; slow idle head drift.
Turn changes cross-fade over 0.4 s.
Output: scene.npz with per-character raw control frames (25 fps over the whole scene) and head yaw/pitch/roll (deg,
yaw + = turn to own left, pitch + = up, roll + = right ear down).
"""
import json, sys, numpy as np, subprocess
sys.path.insert(0, '/home/claude/face'); sys.path.insert(0, '/mnt/user-data/outputs/speech')
import analyze as an

FPS = 25
D = '/mnt/user-data/uploads/Prophecy/Saved/Speech/ab_apples_occ_fv_tag/v4/'
S = '/tmp/claude-0/-home-claude/0fe64c57-808d-5039-ab94-85f914c99794/scratchpad/'
LINES = [f'{i:02d}_{s}' for i, s in enumerate(['S1', 'S2'] * 4)]
rng = np.random.default_rng(7)
E = lambda k: 'CTRL_expressions.' + k

def dur(n):
    """decoded length (the mp3 container duration includes encoder padding: ~0.03-0.05 s per line drift)"""
    pcm = subprocess.run(['ffmpeg', '-v', 'error', '-i', D + n + '.mp3', '-f', 's16le', '-ac', '1', '-ar', '44100', '-'], capture_output=True).stdout
    return len(pcm) / 2 / 44100

# ---------- timeline ----------
durs = [dur(n) for n in LINES]; starts = np.concatenate([[0], np.cumsum(durs)])[:-1]; T = sum(durs)
NF = int(round(T * FPS)); tg = np.arange(NF) / FPS
mha = json.load(open(S + 'mha_frames.json'))
info = {}
for i, n in enumerate(LINES):
    al = json.load(open(D + n + '.json'))['alignment']
    ws = an.words(al)
    snd = an.load(D + n + '.mp3'); t, st = an.pitch(snd, n.endswith('S1')); wp = an.word_pitch(t, st, ws)
    info[n] = dict(words=[(w, s, e, p[0]) for (w, s, e), p in zip(ws, wp)], start=starts[i], dur=durs[i], spk=n[-2:])

# ---------- Unreal speaker tracks (30 fps raw dicts + head) ----------
def unreal_at(n, tl):
    fr = mha[n]['frames']; f = tl * 30; i0 = int(np.clip(np.floor(f), 0, len(fr) - 1)); i1 = min(i0 + 1, len(fr) - 1); a = f - np.floor(f)
    if f <= 0: i0 = i1 = 0; a = 0
    keys = set(fr[i0]) | set(fr[i1])
    raw = {k: (1 - a) * fr[i0].get(k, 0) + a * fr[i1].get(k, 0) for k in keys}
    h = mha[n]['head']; hv = []
    for k in ('HeadYaw', 'HeadPitch', 'HeadRoll'):
        arr = h[k]; hv.append((1 - a) * arr[min(i0, len(arr) - 1)] + a * arr[min(i1, len(arr) - 1)])
    # UE yaw + = turn right -> ours + = turn left; pitch + = up; roll kept
    return raw, np.array([-hv[0], hv[1], hv[2]])

# ---------- primitives ----------
def env(t, t0, t1, att=0.25, rel=0.45):
    """smooth plateau envelope 0..1 between t0 and t1"""
    up = np.clip((t - (t0 - att)) / att, 0, 1); dn = np.clip(((t1 + rel) - t) / rel, 0, 1)
    s = lambda x: x * x * (3 - 2 * x)
    return s(up) * s(dn)

def blink_curve(t, t0, long=False):
    c, h, o = (0.12, 0.18, 0.26) if long else (0.09, 0.03, 0.19)   # fast close, slow asymmetric open
    x = t - t0; v = np.zeros_like(t)
    m = (x >= 0) & (x < c); v[m] = (x[m] / c) ** 2
    m = (x >= c) & (x < c + h); v[m] = 1
    m = (x >= c + h) & (x < c + h + o); u = (x[m] - c - h) / o; v[m] = 1 - (1 - (1 - u) ** 2.2)
    return v

def nod_curve(t, t0, amp, cycles=1, swing_up=False, T1=0.55):
    """pitch offset (deg, negative = down)"""
    v = np.zeros_like(t)
    for k in range(cycles):
        a = amp * (0.6 ** k); s0 = t0 + k * T1 * 0.85
        x = (t - s0) / T1; m = (x >= 0) & (x <= 1)
        v[m] += -a * np.sin(np.pi * x[m]) ** 2 * (1 + 0.25 * np.sin(np.pi * x[m]))
    if swing_up:
        x = (t - (t0 - 0.25)) / 0.3; m = (x >= 0) & (x <= 1); v[m] += 0.35 * amp * np.sin(np.pi * x[m])
    return v

def drift(t, seed, amp):
    r = np.random.default_rng(seed); out = np.zeros_like(t)
    for f, a in ((0.07, 1.0), (0.13, 0.6), (0.23, 0.35)):
        out += a * np.sin(2 * np.pi * (f * r.uniform(0.8, 1.2)) * t + r.uniform(0, 6.28))
    return amp * out / 1.95

# ---------- listener script (by meaning; times are line-local, keyed to the spoken words) ----------
def W(n, k, edge='s'):  # time of word k start/end in line n
    w = info[n]['words'][k]; return w[1] if edge == 's' else w[2]

R = []   # (line, control_dict, t0, t1, att, rel)
def react(n, ctrl, t0, t1, att=0.25, rel=0.5): R.append((n, ctrl, t0, t1, att, rel))
SMILE = lambda a: {'mouthCornerPullL': a, 'mouthCornerPullR': a, 'eyeCheekRaiseL': 0.5 * a, 'eyeCheekRaiseR': 0.5 * a}
BROWUP = lambda a: {'browRaiseInL': a, 'browRaiseInR': a, 'browRaiseOuterL': 0.7 * a, 'browRaiseOuterR': 0.7 * a}
FROWN = lambda a: {'browDownL': a, 'browDownR': a, 'browLateralL': 0.5 * a, 'browLateralR': 0.5 * a}
PRESS = lambda a: {'mouthLipsPressL': a, 'mouthLipsPressR': a, 'mouthCornerDepressL': 0.4 * a, 'mouthCornerDepressR': 0.4 * a}
def merge(*ds):
    o = {}
    for d in ds:
        for k, v in d.items(): o[k] = o.get(k, 0) + v
    return o
NOD = []   # (line, t0, amp, cycles, swing_up, long_blink)
TILT = []  # (line, t0, t1, roll_deg, pitch_deg, yaw_deg)
GAZE = []  # (line, t0, t1, look dict)  look: {'L': deg, 'D': deg} relative aversion (L = toward own left)

# 00 seller greets + price. Customer: polite smile at the greeting, small nod at "picked at dawn", sceptical brows at the price.
n = '00_S1'
react(n, SMILE(0.22), W(n, 0, 's') + 0.3, W(n, 2, 'e'))
NOD.append((n, W(n, 5, 'e') + 0.12, 3.0, 1, False, False))
react(n, merge(BROWUP(0.28), PRESS(0.18)), W(n, 7, 's') + 0.2, W(n, 9, 'e') + 0.3, rel=0.4)
TILT.append((n, W(n, 8, 's'), W(n, 9, 'e') + 0.4, 3.0, 1.0, 0))
# 01 customer: "Two coins? They look a little bruised to me." Seller: brows up at "two coins?", offended frown at "bruised", no nod.
n = '01_S2'
react(n, BROWUP(0.3), W(n, 1, 's') + 0.15, W(n, 1, 'e') + 0.2, rel=0.35)
react(n, merge(FROWN(0.32), PRESS(0.15)), W(n, 6, 's') + 0.15, W(n, 6, 'e') + 0.35, att=0.3, rel=0.4)
TILT.append((n, W(n, 6, 's') + 0.1, W(n, 6, 'e') + 0.3, 0, 2.0, 0))  # head pulls back slightly
# 02 seller: "Bruised? Those are freckles. Apples have freckles too." Customer: amused smile building on "freckles", nod at the end.
n = '02_S1'
react(n, SMILE(0.18), W(n, 3, 's') + 0.35, W(n, 4, 's'))
react(n, merge(SMILE(0.32), {'browRaiseOuterL': 0.12}), W(n, 6, 's') + 0.3, W(n, 9, 'e') + 0.5, rel=0.6)
NOD.append((n, W(n, 9, 'e') + 0.15, 3.5, 2, False, True))
# 03 customer haggles: "Then the freckles cost one coin, and the apples another." Seller: brows up at "one coin" (sees the trap),
# rueful long blink + small head shake + crooked smile at the end.
n = '03_S2'
react(n, BROWUP(0.26), W(n, 4, 's') + 0.2, W(n, 5, 'e') + 0.1, rel=0.4)
react(n, merge(SMILE(0.16), {'mouthCornerPullL': 0.08}), W(n, 10, 's') + 0.2, W(n, 10, 'e') + 0.5)
TILT.append((n, W(n, 9, 's'), W(n, 10, 'e') + 0.3, -2.0, -1.0, 0))
SHAKE = [(n, W(n, 10, 's') + 0.1, 2.5)]
# 04 seller: "Ah, you are a hard woman. One and a half, and I add a pear." Customer: proud smile + nod at "hard woman",
# thinking glance down at "one and a half", brows up + smile at "I add a pear", nod.
n = '04_S1'
react(n, SMILE(0.3), W(n, 3, 's') + 0.2, W(n, 4, 'e') + 0.2)
NOD.append((n, W(n, 4, 'e') + 0.1, 3.0, 1, False, False))
GAZE.append((n, W(n, 6, 's') + 0.1, W(n, 8, 'e') - 0.05, {'L': -7, 'D': 9}))
react(n, merge(BROWUP(0.22), SMILE(0.22)), W(n, 10, 's') + 0.25, W(n, 12, 'e') + 0.3)
NOD.append((n, W(n, 12, 'e') + 0.18, 3.5, 1, False, False))
# 05 customer: "One coin and the pear, and I come back tomorrow." Seller: frown at "one coin", softens at "come back tomorrow":
# long blink (sigh), head tilt, small smile, slow nod.
n = '05_S2'
react(n, FROWN(0.22), W(n, 1, 's') + 0.15, W(n, 4, 'e'), rel=0.35)
react(n, SMILE(0.2), W(n, 6, 's') + 0.2, W(n, 7, 'e') + 0.5)
TILT.append((n, W(n, 6, 's'), W(n, 7, 'e') + 0.4, 2.5, 0, 0))
NOD.append((n, W(n, 7, 'e') + 0.2, 2.5, 1, False, True))
# 06 seller: "Every day you come back, and every day I lose money. Fine. One coin." Customer: knowing smile, nod at "lose money",
# bigger smile + double affirmative nod at "Fine. One coin." (deal closed, swing-up allowed at talk end).
n = '06_S1'
react(n, SMILE(0.18), W(n, 2, 's') + 0.3, W(n, 7, 'e'))
NOD.append((n, W(n, 7, 'e') + 0.12, 2.5, 1, False, False))
react(n, SMILE(0.36), W(n, 8, 's') + 0.25, W(n, 11, 'e') + 0.6, rel=0.6)
NOD.append((n, W(n, 11, 'e') + 0.1, 4.5, 2, True, True))
# 07 customer: "You never lose money. Thank you, old friend." Seller: caught smirk + head tilt + glance down, then warm smile, nod.
n = '07_S2'
react(n, merge(SMILE(0.2), {'mouthCornerPullL': 0.1}), W(n, 2, 's') + 0.2, W(n, 3, 'e') + 0.2)
TILT.append((n, W(n, 2, 's'), W(n, 3, 'e') + 0.3, -2.5, 0, 0))
GAZE.append((n, W(n, 3, 's') + 0.1, W(n, 3, 'e') - 0.1, {'L': 0, 'D': 8}))
react(n, SMILE(0.34), W(n, 4, 's') + 0.2, W(n, 6, 'e') + 0.8, rel=0.8)
NOD.append((n, W(n, 6, 'e') + 0.12, 3.5, 1, False, True))

def phrase_ends(n):
    """speaker unit ends: words ending with punctuation, or followed by a pause >= 0.15 s"""
    ws = info[n]['words']; out = []
    for k, (w, s, e, p) in enumerate(ws):
        gap = ws[k + 1][1] - e if k + 1 < len(ws) else 9
        if w[-1] in '.,!?;' or gap >= 0.15: out.append((e, w[-1] in '.!?', gap))
    return out

# ---------- build per-character tracks ----------
CTRL_SET = set()
def track(char):
    other = 'S2' if char == 'S1' else 'S1'
    raw = [dict() for _ in range(NF)]; head = np.zeros((NF, 3)); gaze = np.zeros((NF, 2))  # gaze: (L deg, D deg) aversion
    seg = np.searchsorted(starts, tg, side='right') - 1
    blinks = []  # (global t, long)
    # per-line state functions
    def line_state(i, tl):
        n = LINES[i]
        if info[n]['spk'] == char:
            r, h = unreal_at(n, np.clip(tl, 0, durs[i] - 1e-3)); return r, h
        r = {}
        for (ln, ctrl, t0, t1, att, rel) in R:
            if ln != n: continue
            e_ = float(env(np.array([tl]), t0, t1, att, rel)[0])
            for k, v in ctrl.items(): r[E(k)] = max(r.get(E(k), 0), v * e_)
        # smile mimicry of the speaker (delayed 0.45 s, 30 %)
        sr, _ = unreal_at(n, np.clip(tl - 0.45, 0, durs[i] - 1e-3))
        for k in ('mouthCornerPullL', 'mouthCornerPullR', 'eyeCheekRaiseL', 'eyeCheekRaiseR'):
            r[E(k)] = max(r.get(E(k), 0), 0.3 * sr.get(E(k), 0))
        return r, np.zeros(3)
    H = 0.2
    for f, t in enumerate(tg):
        i = int(np.clip(seg[f], 0, len(LINES) - 1)); tl = t - starts[i]
        r, h = line_state(i, tl)
        # cross-fade at turn boundaries
        if i + 1 < len(LINES) and t > starts[i + 1] - H:
            w = (t - (starts[i + 1] - H)) / (2 * H); w = w * w * (3 - 2 * w)
            r2, h2 = line_state(i + 1, t - starts[i + 1]); r = {k: (1 - w) * r.get(k, 0) + w * r2.get(k, 0) for k in set(r) | set(r2)}; h = (1 - w) * h + w * h2
        elif i > 0 and t < starts[i] + H:
            w = (t - (starts[i] - H)) / (2 * H); w = w * w * (3 - 2 * w)
            r0, h0 = line_state(i - 1, t - starts[i - 1]); r = {k: w * r.get(k, 0) + (1 - w) * r0.get(k, 0) for k in set(r) | set(r0)}; h = w * h + (1 - w) * h0
        raw[f] = r; head[f] = h
    # listener head: drift + nods + tilts + small shakes, faded in/out with the listening weight
    lw = np.zeros(NF)
    for i, n in enumerate(LINES):
        if info[n]['spk'] != char: lw = np.maximum(lw, env(tg, starts[i], starts[i] + durs[i], 0.4, 0.4))
    dr = np.stack([drift(tg, (1 if char == 'S1' else 5), 2.0), drift(tg, (2 if char == 'S1' else 6), 1.2), drift(tg, (3 if char == 'S1' else 7), 0.9)], 1)
    head += dr * lw[:, None]
    for (n, t0, amp, cyc, sw, lb) in NOD:
        if info[n]['spk'] == char: continue
        g0 = starts[LINES.index(n)] + t0; head[:, 1] += nod_curve(tg, g0, amp * rng.uniform(0.85, 1.15), cyc, sw)
        if lb: blinks.append((g0 + 0.05, True))
    for (n, t0, t1, rl, pt, yw) in TILT:
        if info[n]['spk'] == char: continue
        e_ = env(tg, starts[LINES.index(n)] + t0, starts[LINES.index(n)] + t1, 0.35, 0.6)
        head += np.outer(e_, [yw, pt, rl])
    for (n, t0, amp) in (SHAKE if char != '' else []):
        if info[n]['spk'] == char: continue
        x = (tg - (starts[LINES.index(n)] + t0)) / 0.9; m = (x >= 0) & (x <= 1)
        head[m, 0] += amp * np.sin(2 * np.pi * x[m]) * np.sin(np.pi * x[m])
    # gaze: listener aversions (authored); speaker aversion at turn start (Kendon: >70 % of turns start looking away)
    for (n, t0, t1, lk) in GAZE:
        if info[n]['spk'] == char: continue
        e_ = env(tg, starts[LINES.index(n)] + t0, starts[LINES.index(n)] + t1, 0.07, 0.09)
        gaze[:, 0] += e_ * lk['L']; gaze[:, 1] += e_ * lk['D']
        blinks.append((starts[LINES.index(n)] + t0 - 0.07, False))
    for i, n in enumerate(LINES):
        if info[n]['spk'] != char: continue
        w0 = info[n]['words'][0][1]; g0 = starts[i] + max(w0 - 0.15, 0.05)
        length = min(0.9, 0.35 * durs[i]); away = rng.uniform(9, 13)
        e_ = env(tg, g0 + 0.06, g0 + length, 0.06, 0.09)
        gaze[:, 0] += e_ * (-away * 0.8); gaze[:, 1] += e_ * (away * 0.5)   # away from the partner, slightly down
        if rng.random() < 0.6: blinks.append((g0 - 0.02, False))
    # blinks: speaker at own phrase ends / pauses, listener at the speaker's unit ends
    for i, n in enumerate(LINES):
        for (e, final, gap) in phrase_ends(n):
            g = starts[i] + e
            if info[n]['spk'] == char:
                if gap >= 0.15 or final: blinks.append((g + rng.uniform(0.0, 0.08), False))
            else:
                if final and rng.random() < 0.75: blinks.append((g + rng.uniform(0.0, 0.06), False))
    # gaze-evoked blinks with fast head turns (> 40 deg/s) in the Unreal head motion
    hv = np.abs(np.gradient(head[:, 0], 1 / FPS)) + np.abs(np.gradient(head[:, 1], 1 / FPS))
    for f in np.where((hv[1:] > 40) & (hv[:-1] <= 40))[0]: blinks.append((tg[f], False))
    # thin out (min 1.1 s apart), then fill silences longer than ~4.5 s
    blinks.sort(); kept = []
    for b in blinks:
        if not kept or b[0] - kept[-1][0] >= 1.1: kept.append(b)
        elif b[1] and not kept[-1][1]: kept[-1] = b
    filled = list(kept); edges = [0.0] + [b[0] for b in kept] + [T]
    for a, b in zip(edges[:-1], edges[1:]):
        x = a + rng.uniform(2.6, 4.0)
        while x < b - 1.2: filled.append((x, False)); x += rng.uniform(2.8, 4.5)
    filled.sort()
    bl = np.zeros(NF)
    for (t0, lg) in filled: bl = np.maximum(bl, blink_curve(tg, t0, lg))
    # eyes: hold gaze on the partner (base cheat toward partner) + VOR against head motion + aversions
    base_l = 12.0 if char == 'S1' else -12.0   # S1 sits screen-left and turns to its left toward S2
    eye_l = base_l - head[:, 0] + gaze[:, 0] * (1 if char == 'S1' else -1)
    eye_d = head[:, 1] + gaze[:, 1]            # pitch up -> eyes look down to stay on target
    for f in range(NF):
        r = raw[f]
        r[E('eyeBlinkL')] = max(r.get(E('eyeBlinkL'), 0), bl[f]); r[E('eyeBlinkR')] = max(r.get(E('eyeBlinkR'), 0), bl[f])
        L_, Dn = eye_l[f], eye_d[f]
        for s in 'LR':
            r[E('eyeLookLeft' + s)] = max(L_, 0) / 40; r[E('eyeLookRight' + s)] = max(-L_, 0) / 40
            r[E('eyeLookDown' + s)] = max(Dn, 0) / 38; r[E('eyeLookUp' + s)] = max(-Dn, 0) / 30
        raw[f] = {k: float(v) for k, v in r.items() if abs(v) > 1e-4}
    print(char, 'blinks', len(filled), 'per min %.1f' % (len(filled) / T * 60), 'nods', sum(1 for x in NOD if info[x[0]]['spk'] != char))
    return raw, head, filled

if __name__ == '__main__':
    out = {}
    for c in ('S1', 'S2'):
        raw, head, bl = track(c)
        out[c] = dict(raw=raw, head=head.tolist(), blinks=bl)
    json.dump(dict(fps=FPS, T=T, starts=starts.tolist(), lines=LINES, chars=out), open(S + 'dialog_tracks.json', 'w'))
    print('frames', NF, 'T %.2f' % T)
