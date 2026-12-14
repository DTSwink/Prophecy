"""Scene-generic version of dialog_layer.py's shared helpers (timeline, word info, Unreal speaker frames, envelopes).
The apples scripts import dialog_layer (hard-wired to the apples scene); new scenes import this with a config JSON:
  SCENE_CFG=/home/claude/face/scenes/<name>/scene.json
config: {name, audio_dir (NN_Sx.mp3 + .json with 'alignment'), lines [ids], male {S1: bool, S2: bool},
         mha_frames (json from mha_frames_scene.py), emo [[char, line, w0, w1, preset, intensity], ...], ...}"""
import json, os, sys, subprocess, numpy as np
sys.path.insert(0, '/home/claude/face'); sys.path.insert(0, '/mnt/user-data/outputs/speech')
import analyze as an

CFG = json.load(open(os.environ['SCENE_CFG']))
SD = os.path.dirname(os.path.abspath(os.environ['SCENE_CFG'])) + '/'
FPS = 25
D = CFG['audio_dir'].rstrip('/') + '/'
S = SD   # outputs of this scene go next to its config
LINES = CFG['lines']
E = lambda k: 'CTRL_expressions.' + k

def dur(n):
    pcm = subprocess.run(['ffmpeg', '-v', 'error', '-i', D + n + '.mp3', '-f', 's16le', '-ac', '1', '-ar', '44100', '-'], capture_output=True).stdout
    return len(pcm) / 2 / 44100

durs = [dur(n) for n in LINES]; starts = np.concatenate([[0], np.cumsum(durs)])[:-1]; T = sum(durs) + CFG.get('tail', 0.0)   # tail: silent end (fight)
NF = int(round(T * FPS)); tg = np.arange(NF) / FPS
info = {}
for i, n in enumerate(LINES):
    al = json.load(open(D + n + '.json'))['alignment']
    ws = an.words(al)
    snd = an.load(D + n + '.mp3'); t, st = an.pitch(snd, CFG.get('male', {}).get(n[-2:], n.endswith('S1'))); wp = an.word_pitch(t, st, ws)
    info[n] = dict(words=[(w, s, e, p[0]) for (w, s, e), p in zip(ws, wp)], start=starts[i], dur=durs[i], spk=n[-2:])

mha = json.load(open(CFG['mha_frames'])) if os.path.exists(CFG.get('mha_frames', '')) else {}

def unreal_at(n, tl):
    if n not in mha: return {}, np.zeros(3)   # no Unreal solve yet (preview builds)
    fr = mha[n]['frames']; f = tl * 30; i0 = int(np.clip(np.floor(f), 0, len(fr) - 1)); i1 = min(i0 + 1, len(fr) - 1); a = f - np.floor(f)
    if f <= 0: i0 = i1 = 0; a = 0
    keys = set(fr[i0]) | set(fr[i1])
    raw = {k: (1 - a) * fr[i0].get(k, 0) + a * fr[i1].get(k, 0) for k in keys}
    h = mha[n]['head']; hv = []
    for k in ('HeadYaw', 'HeadPitch', 'HeadRoll'):
        arr = h.get(k, [0]); hv.append((1 - a) * arr[min(i0, len(arr) - 1)] + a * arr[min(i1, len(arr) - 1)])
    return raw, np.array([-hv[0], hv[1], hv[2]])

def env(t, t0, t1, att=0.25, rel=0.45):
    up = np.clip((t - (t0 - att)) / att, 0, 1); dn = np.clip(((t1 + rel) - t) / rel, 0, 1)
    s = lambda x: x * x * (3 - 2 * x)
    return s(up) * s(dn)

def blink_curve(t, t0, long=False):
    c, h, o = (0.12, 0.18, 0.26) if long else (0.09, 0.03, 0.19)
    x = t - t0; v = np.zeros_like(t)
    m = (x >= 0) & (x < c); v[m] = (x[m] / c) ** 2
    m = (x >= c) & (x < c + h); v[m] = 1
    m = (x >= c + h) & (x < c + h + o); u = (x[m] - c - h) / o; v[m] = 1 - (1 - (1 - u) ** 2.2)
    return v

def phrase_ends(n):
    ws = info[n]['words']; out = []
    for k, (w, s, e, p) in enumerate(ws):
        gap = ws[k + 1][1] - e if k + 1 < len(ws) else 9
        if w[-1] in '.,!?;' or gap >= 0.15: out.append((e, w[-1] in '.!?', gap))
    return out
