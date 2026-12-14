"""MetaHuman face-control animation (per frame) -> Boss vertex deltas, through the numpy RigLogic of Ada.dna.

Same transfer as bake.py (LOD0-quality head sampled at LOD3, other parts LOD3, Ada->Boss correspondence + similarity).
frames: list of {raw control name (e.g. 'CTRL_expressions.jawOpen'): value}
"""
import numpy as np, sys, os, pickle
sys.path.insert(0, '/home/claude/face')
from rl import evaluate
from bake import lod0_to_lod3_sampler
F = '/home/claude/face/'
PARTS = {7: 26, 1: 27, 2: 28, 3: 29, 4: 30, 6: 31, 5: 32}

class Baker:
    def __init__(self):
        self.d0 = dict(np.load(F + 'ada_head_lod0.npz'))
        self.D = {m: dict(np.load(F + f'ada_m{am}.npz')) for m, am in PARTS.items()}
        cache = F + 'lod_sampler.pkl'
        if os.path.exists(cache): self.tri, self.bw = pickle.load(open(cache, 'rb'))
        else:
            self.tri, self.bw, _ = lod0_to_lod3_sampler(self.d0, self.D[7]); pickle.dump((self.tri, self.bw), open(cache, 'wb'))
        al = np.load(F + 'align.npz'); self.sc, self.R = float(al['sc']), al['R']
        self.corr = dict(np.load(F + 'corr.npz'))
        self.names = list(self.d0['raw_names'])
        self.idx = {n: i for i, n in enumerate(self.names)}
        self.n0 = evaluate(self.d0, np.zeros(len(self.names)))
        self.nm = {m: evaluate(self.D[m], np.zeros(len(self.D[m]['raw_names']))) for m in PARTS}
        self.bidx = np.concatenate([self.corr[f'b{m}'] for m in PARTS])

    def vec(self, d, ctrl):
        names = d['raw_names']; x = np.zeros(len(names))
        ix = self.idx if d is self.d0 else {n: i for i, n in enumerate(names)}
        for k, v in ctrl.items():
            i = ix.get(k)
            if i is not None: x[i] = v
        return x

    def frame(self, ctrl):
        """-> world-space deltas (len(self.bidx), 3) for boss vertices self.bidx"""
        p0 = evaluate(self.d0, self.vec(self.d0, ctrl)) - self.n0
        head = (p0[self.tri] * self.bw[:, :, None]).sum(1)
        out = []
        for m in PARTS:
            delta = head if m == 7 else evaluate(self.D[m], self.vec(self.D[m], ctrl)) - self.nm[m]
            out.append((self.sc * (self.R @ delta[self.corr[f'a{m}']].T)).T)
        return np.concatenate(out)
