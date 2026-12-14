"""Can the emotion levels reuse the A5 PCA basis already on the laptop (then only coefficients travel)?
Projects each cached level onto dialog_A5's basis and reports reconstruction error; writes the compact pack if OK."""
import numpy as np, sys
S = '/tmp/claude-0/-home-claude/0fe64c57-808d-5039-ab94-85f914c99794/scratchpad/'
G = sys.argv[1:]
A5 = np.load(S + 'dialog_A5.npz'); mu = A5['mu'].astype(np.float64); Bf = A5['basis'].astype(np.float64)
Q, _ = np.linalg.qr(Bf.T)   # orthonormalised span (float16 rounding)
cs, ws, worst = {'S1': [], 'S2': []}, {'S1': [], 'S2': []}, 0
for g in G:
    a = np.load(S + f'levels/g{g}.npz')
    for c in ('S1', 'S2'):
        X = a['D_' + c].reshape(len(a['D_' + c]), -1).astype(np.float64) - mu
        # least-squares coefficients in the stored (float16) basis, exactly what the laptop glb uses
        C = np.linalg.lstsq(Bf.T, X.T, rcond=None)[0].T
        e = np.abs(C @ Bf - X).max() * 1000; worst = max(worst, e); print('gain', g, c, 'max err mm %.3f' % e)
        cs[c].append(C.astype(np.float32)); ws[c].append(a['w_' + c])
print('worst mm', round(worst, 3))
np.savez_compressed(S + 'dialog_levels_on_A5.npz', levels=np.array([float(g) for g in G], np.float32),
    c_S1=np.stack(cs['S1']).astype(np.float16), c_S2=np.stack(cs['S2']).astype(np.float16),
    w_S1=np.stack(ws['S1']).astype(np.float16), w_S2=np.stack(ws['S2']).astype(np.float16))
