"""Scene copy of mha_to_frames.py: MetaHuman audio-driven export (out/line_NN_Sx.json, sparse key curves) -> frames.json for compare_render.bake"""
import json, sys, glob, os, numpy as np
sys.path.insert(0, '/home/claude/face')
from controls import mha_frame
src, dst = sys.argv[1], sys.argv[2]
out = {}
for f in sorted(glob.glob(os.path.join(src, 'line_*.json'))):
    r = json.load(open(f)); line = os.path.basename(f)[5:-5]
    n = int(r['processed_frames']); t = np.arange(n) / 30.0
    cur = {}
    for k, (kt, kv) in r['curves'].items():
        if not k.startswith('CTRL_expressions_'): continue
        if len(kv) <= 2 and (not len(kv) or np.ptp(kv) == 0): continue  # untouched by the solver (nose wrinkle exports as a flat 1.0)
        cur[k] = np.interp(t, kt, kv) if len(kt) else np.zeros(n)
    head = {k: (np.interp(t, *r['curves'][k]) if len(r['curves'][k][0]) else np.zeros(n)).tolist()
            for k in ('HeadYaw', 'HeadPitch', 'HeadRoll') if k in r['curves']}
    out[line] = {'fps': 30, 'frames': [mha_frame({k: float(v[i]) for k, v in cur.items()}) for i in range(n)], 'head': head}
    print(line, n, 'frames')
json.dump(out, open(dst, 'w'))
