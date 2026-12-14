"""dialog_tracks.json -> per-character Boss vertex deltas (PCA-compressed, shared basis) + wrinkle map weights -> dialog.npz"""
import json, sys, numpy as np, time
sys.path.insert(0, '/home/claude/face')
from anim_bake import Baker
from anim_mapweights import weights, NAMES
S = '/tmp/claude-0/-home-claude/0fe64c57-808d-5039-ab94-85f914c99794/scratchpad/'
TAG = sys.argv[1] if len(sys.argv) > 1 else ''
d = json.load(open(S + (f'dialog_tracks_{TAG}.json' if TAG else 'dialog_tracks.json'))); B = Baker(); out = {}; Ds = []
t0 = time.time()
for c in ('S1', 'S2'):
    raw = d['chars'][c]['raw']
    D = np.stack([B.frame(f) for f in raw]).astype(np.float32); Ds.append(D)
    out['w_' + c] = np.array([weights(f) for f in raw], np.float32)
    out['h_' + c] = np.array(d['chars'][c]['head'], np.float32)
    print(c, D.shape, round(time.time() - t0), 's', flush=True)
X = np.concatenate([x.reshape(len(x), -1) for x in Ds]); mu = X.mean(0)
U, s, Vt = np.linalg.svd(X - mu, full_matrices=False)
K = int(np.searchsorted(np.cumsum(s ** 2) / np.sum(s ** 2), 0.99999)) + 1; K = max(K, 40)
basis = Vt[:K]; C = (X - mu) @ basis.T
err = np.abs((C @ basis + mu) - X).max(); print('PCA K', K, 'max err mm', err * 1000)
n1 = len(Ds[0])
np.savez_compressed(S + (f'dialog_{TAG}.npz' if TAG else 'dialog.npz'), bidx=B.bidx, names=np.array(NAMES), mu=mu.astype(np.float32), basis=basis.astype(np.float16),
                    c_S1=C[:n1].astype(np.float32), c_S2=C[n1:].astype(np.float32), fps=d['fps'], **out)
