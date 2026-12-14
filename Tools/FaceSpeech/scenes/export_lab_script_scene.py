"""Scene copy of export_lab_script.py: word timings + pitch prominence + phrase ends per line, and the script-emotion
events (same timing rules as dialog_scene3.emotion_envelopes, before gain) -> the lab's script.json.
usage: SCENE_CFG=<scene.json> python export_lab_script_scene.py <out.json>"""
import sys, json
sys.path.insert(0, '/home/claude/face')
import dlscene as d
OUT = sys.argv[1]
lines = []
for i, n in enumerate(d.LINES):
    I = d.info[n]
    lines.append(dict(id=n, spk=I['spk'], start=float(d.starts[i]), dur=float(d.durs[i]),
                      words=[[w, round(float(s), 3), round(float(e), 3), (round(float(p), 2) if p == p else 0.0)] for (w, s, e, p) in I['words']],
                      phraseEnds=[[round(float(e), 3), bool(f), round(float(g), 3)] for (e, f, g) in d.phrase_ends(n)]))
ev = []
for (c, ln, w0, w1, pre, inten) in d.CFG['emo']:
    g = float(d.starts[d.LINES.index(ln)]); ws = d.info[ln]['words']; spk = d.info[ln]['spk'] == c
    on, att, off = (g + ws[w0][1] - 0.3, 0.5, g + ws[w1][2]) if spk else (g + ws[w0][2] + 0.4, 1.0, g + ws[w1][2] + 0.6)
    ev.append(dict(char=c, line=ln, preset=pre, intensity=inten, on=round(on, 3), attack=att, off=round(off, 3), speaking=spk))
json.dump(dict(T=float(d.T), lines=lines, emotions=ev), open(OUT, 'w'), indent=0)
print('lines', len(lines), 'emotion events', len(ev))
