"""Scene bake for the Dialogue Lab (scene-generic version of bake_dialog.py + levels_on_a5.py), cloud, numpy RigLogic.
  python bake_scene.py base  <scene_dir> <tag>        dialog_tracks_<tag>_g1.6.json -> dialog_<tag>.npz (PCA basis, approved gain)
  python bake_scene.py level <scene_dir> <tag> <g>    dialog_tracks_<tag>_g<g>.json -> levels/<tag>_g<g>.npz (coefficients in that basis)
  python bake_scene.py pack  <scene_dir> <tag> <g...> -> dialog_levels_<tag>.npz (lab Emotion slider levels, like dialog_levels_on_A5)"""
import json, sys, os, time, numpy as np
sys.path.insert(0, '/home/claude/face')
from anim_mapweights import weights, NAMES
cmd, SD, TAG = sys.argv[1], sys.argv[2].rstrip('/') + '/', sys.argv[3]
os.makedirs(SD + 'levels', exist_ok=True)

def bake(g):
    from anim_bake import Baker
    d = json.load(open(SD + f'dialog_tracks_{TAG}_g{g}.json')); B = Baker(); out = {}; t0 = time.time()
    for c in ('S1', 'S2'):
        raw = d['chars'][c]['raw']
        out['D_' + c] = np.stack([B.frame(f) for f in raw]).astype(np.float32)
        out['w_' + c] = np.array([weights(f) for f in raw], np.float32)
        out['h_' + c] = np.array(d['chars'][c]['head'], np.float32)
        print(TAG, g, c, out['D_' + c].shape, round(time.time() - t0), 's', flush=True)
    return B, d, out

if cmd == 'base':
    B, d, o = bake('1.6')
    Ds = [o['D_S1'], o['D_S2']]
    X = np.concatenate([x.reshape(len(x), -1) for x in Ds]); mu = X.mean(0)
    U, s, Vt = np.linalg.svd(X - mu, full_matrices=False)
    K = int(np.searchsorted(np.cumsum(s ** 2) / np.sum(s ** 2), 0.99999)) + 1; K = min(max(K, 40), int(os.environ.get('KMAX', 80)))   # 80: <= 0.35 mm, keeps the glb ~18 MB
    basis = Vt[:K]; C = (X - mu) @ basis.T
    print('PCA K', K, 'max err mm', np.abs((C @ basis + mu) - X).max() * 1000)
    n1 = len(Ds[0])
    np.savez_compressed(SD + f'dialog_{TAG}.npz', bidx=B.bidx, names=np.array(NAMES), mu=mu.astype(np.float32), basis=basis.astype(np.float16),
                        c_S1=C[:n1].astype(np.float32), c_S2=C[n1:].astype(np.float32), fps=d['fps'],
                        w_S1=o['w_S1'], w_S2=o['w_S2'], h_S1=o['h_S1'], h_S2=o['h_S2'])
    # the approved level in the stored (float16) basis, as the other levels
    Bf = basis.astype(np.float16).astype(np.float64)
    lv = {('c_' + c): np.linalg.lstsq(Bf.T, (D.reshape(len(D), -1) - mu).T.astype(np.float64), rcond=None)[0].T.astype(np.float32) for c, D in zip(('S1', 'S2'), Ds)}
    np.savez(SD + f'levels/{TAG}_g1.6.npz', w_S1=o['w_S1'], w_S2=o['w_S2'], **lv)
elif cmd == 'level':
    g = sys.argv[4]; A = np.load(SD + f'dialog_{TAG}.npz'); mu = A['mu'].astype(np.float64); Bf = A['basis'].astype(np.float64)
    _, d, o = bake(g); out = {}
    for c in ('S1', 'S2'):
        X = o['D_' + c].reshape(len(o['D_' + c]), -1).astype(np.float64) - mu
        C = np.linalg.lstsq(Bf.T, X.T, rcond=None)[0].T
        print('gain', g, c, 'max err mm %.3f' % (np.abs(C @ Bf - X).max() * 1000), flush=True)
        out['c_' + c] = C.astype(np.float32); out['w_' + c] = o['w_' + c]
    np.savez(SD + f'levels/{TAG}_g{g}.npz', **out)
else:
    G = sys.argv[4:]; L = [np.load(SD + f'levels/{TAG}_g{g}.npz') for g in G]
    np.savez_compressed(SD + f'dialog_levels_{TAG}.npz', levels=np.array([float(g) for g in G], np.float32),
        c_S1=np.stack([l['c_S1'] for l in L]).astype(np.float16), c_S2=np.stack([l['c_S2'] for l in L]).astype(np.float16),
        w_S1=np.stack([l['w_S1'] for l in L]).astype(np.float16), w_S2=np.stack([l['w_S2'] for l in L]).astype(np.float16))
    print('packed', G)
