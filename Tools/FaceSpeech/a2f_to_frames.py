"""Audio2Face-3D JSON (a2f_run.py output: names, frames [[t, values]]) -> frames.json for compare_render.bake"""
import json, sys, glob, os, numpy as np
sys.path.insert(0, '/home/claude/face')
from controls import arkit_frame
src, dst = sys.argv[1], sys.argv[2]
out = {}
for f in sorted(glob.glob(os.path.join(src, 'occ_*.json'))):
    r = json.load(open(f)); line = os.path.basename(f)[4:-5]
    if not r['frames']: print(line, 'EMPTY', r.get('status')); continue
    t = np.array([x[0] for x in r['frames']]); V = np.array([x[1] for x in r['frames']])
    fps = 30; n = int(t[-1] * fps) + 1; tt = np.arange(n) / fps
    V = np.stack([np.interp(tt, t, V[:, j]) for j in range(V.shape[1])], 1)
    out[line] = {'fps': fps, 'frames': [arkit_frame(dict(zip(r['names'], row))) for row in V]}
    print(line, n, 'frames, src fps ~', round(len(t) / max(t[-1], 1e-6), 1))
json.dump(out, open(dst, 'w'))
