"""Per-frame MetaHuman animated-map weights (wrinkle normal + colour masks) from raw controls, through Ada.dna's
animated-map table (same evaluation as RigLogic: raw + PSD inputs -> piecewise linear -> clamp 0..1)."""
import numpy as np, sys
sys.path.insert(0, '/home/claude/face')
from rl import inputs_from_raw
F = '/home/claude/face/'
d0 = dict(np.load(F + 'ada_head_lod0.npz')); A = np.load(F + 'ada_animmaps.npz')
NAMES = [str(n) for n in A['names']]; RIX = {n: i for i, n in enumerate(d0['raw_names'])}
def weights(raw_dict):
    raw = np.zeros(len(d0['raw_names']))
    for k, v in raw_dict.items():
        i = RIX.get(k)
        if i is not None: raw[i] = v
    x = inputs_from_raw(d0, raw); w = np.zeros(len(NAMES))
    for i, o, a, b, s, c in zip(A['ii'], A['oi'], A['fr'], A['to'], A['sl'], A['cu']):
        lo, hi = min(a, b), max(a, b)
        if lo <= x[i] <= hi: w[o] += s * x[i] + c
    return np.clip(w, 0, 1)
