"""Place the ElevenLabs inner-voice clips on the scene timeline -> one full-scene 16 kHz mono wav per listener.
usage: SCENE_CFG=... python assemble_inner_scene.py <variant tag> <clips_dir> <batch.json> <out_dir>  (scene-generic copy of assemble_inner.py)"""
import json, sys, os, subprocess, numpy as np, wave
sys.path.insert(0, '/home/claude/face')
from dlscene import starts, LINES, T, durs
V, CD, BJ, OUT = sys.argv[1:5]
SR = 16000
batch = json.load(open(BJ)); os.makedirs(OUT, exist_ok=True)
tracks = {c: np.zeros(int(round(T * SR)), np.float32) for c in ('S1', 'S2')}
placed = []
last_end = {'S1': -1, 'S2': -1}
for i, l in enumerate(batch['lines']):
    c = l['speaker']; ln = l['place']['line']; tl = l['place']['t']
    base = f'{CD}/{i:02d}_{c}'
    al = json.load(open(base + '.json'))['alignment']
    chars = al['characters']; st = al['character_start_times_seconds']; en = al['character_end_times_seconds']
    # spoken part only (skip the [tag] characters)
    idx = []; inside = False
    for k, ch in enumerate(chars):
        if ch == '[': inside = True
        if not inside and not ch.isspace(): idx.append(k)
        if ch == ']': inside = False
    s0 = max(st[idx[0]] - 0.04, 0); s1 = en[idx[-1]] + 0.15
    pcm = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', base + '.mp3', '-f', 's16le', '-ac', '1', '-ar', str(SR), '-'],
                                       capture_output=True).stdout, np.int16).astype(np.float32) / 32768
    clip = pcm[int(s0 * SR):int(s1 * SR)].copy()
    fade = int(0.02 * SR); clip[:fade] *= np.linspace(0, 1, fade); clip[-fade:] *= np.linspace(1, 0, fade)
    rms = np.sqrt(np.mean(clip ** 2)) + 1e-9; clip *= 0.08 / rms          # same loudness for every clip (~ -22 dBFS)
    g = starts[LINES.index(ln)] + tl
    line_end = starts[LINES.index(ln)] + durs[LINES.index(ln)]
    g = min(g, line_end - len(clip) / SR + 0.1)        # pull earlier rather than spill into the listener's own turn
    g = max(g, last_end[c] + 0.05)
    a = int(g * SR); b = min(a + len(clip), len(tracks[c]))
    tracks[c][a:b] += clip[:b - a]; last_end[c] = g + len(clip) / SR
    line_end = starts[LINES.index(ln)] + durs[LINES.index(ln)]
    placed.append(dict(i=i, char=c, line=ln, text=l['text'], start=round(g, 3), end=round(g + len(clip) / SR, 3),
                       overruns_line=bool(g + len(clip) / SR > line_end + 0.3)))
for c, x in tracks.items():
    x = np.clip(x, -1, 1)
    with wave.open(f'{OUT}/inner_{V}_{c}.wav', 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype(np.int16).tobytes())
json.dump(placed, open(f'{OUT}/inner_{V}_placement.json', 'w'), indent=1)
for p in placed: print(p)
