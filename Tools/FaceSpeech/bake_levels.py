"""Emotion-gain levels for the Dialogue Lab slider: bake each dialog_tracks_A<g>.json (same scene, only EMO_GAIN differs)
to Boss vertex deltas, then ONE PCA basis over all levels so the lab blends levels by interpolating morph weights.
usage: python bake_levels.py bake <gain>      (caches raw deltas)
       python bake_levels.py pack <g1> <g2>... -> dialog_levels.npz"""
import json, sys, numpy as np, time, os
sys.path.insert(0, '/home/claude/face')
from anim_mapweights import weights, NAMES
S = '/tmp/claude-0/-home-claude/0fe64c57-808d-5039-ab94-85f914c99794/scratchpad/'
C_ = S + 'levels/'; os.makedirs(C_, exist_ok=True)
if sys.argv[1] == 'bake':
    from anim_bake import Baker
    g = sys.argv[2]; d = json.load(open(S + f'dialog_tracks_Ag{g}.json')); B = Baker(); t0 = time.time(); out = {}
    for c in ('S1', 'S2'):
        raw = d['chars'][c]['raw']
        out['D_' + c] = np.stack([B.frame(f) for f in raw]).astype(np.float32)
        out['w_' + c] = np.array([weights(f) for f in raw], np.float32); out['h_' + c] = np.array(d['chars'][c]['head'], np.float32)
        print(g, c, round(time.time() - t0), 's', flush=True)
    np.savez(C_ + f'g{g}.npz', bidx=B.bidx, fps=d['fps'], **out)
else:
    G = sys.argv[2:]; A = [np.load(C_ + f'g{g}.npz') for g in G]
    X = np.concatenate([a['D_' + c].reshape(a['D_' + c].shape[0], -1) for a in A for c in ('S1', 'S2')]); mu = X.mean(0)
    Xc = X - mu; Gm = Xc @ Xc.T; ev, V = np.linalg.eigh(Gm); ev, V = ev[::-1], V[:, ::-1]   # gram trick (rows << cols)
    ev = np.clip(ev, 0, None); K = int(np.searchsorted(np.cumsum(ev) / ev.sum(), 0.99999)) + 1; K = max(K, 40)
    basis = (V[:, :K].T @ Xc) / np.sqrt(ev[:K])[:, None]
    Cf = Xc @ basis.T; err = np.abs(Cf @ basis + mu - X).max(); print('PCA K', K, 'max err mm', err * 1000)
    F = A[0]['D_S1'].shape[0]; Cf = Cf.reshape(len(G), 2, F, K)
    np.savez_compressed(S + 'dialog_levels.npz', bidx=A[0]['bidx'], names=np.array(NAMES), mu=mu.astype(np.float32),
        basis=basis.astype(np.float16), levels=np.array([float(g) for g in G], np.float32), fps=A[0]['fps'],
        c_S1=Cf[:, 0].astype(np.float32), c_S2=Cf[:, 1].astype(np.float32),
        w_S1=np.stack([a['w_S1'] for a in A]), w_S2=np.stack([a['w_S2'] for a in A]), h_S1=A[0]['h_S1'], h_S2=A[0]['h_S2'])
    print('levels', G, 'K', K)
