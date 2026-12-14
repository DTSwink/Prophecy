"""Fit the cruise model (js/cruise.js) on data from tools/cruise_data.mjs.

    python3 tools/fit_cruise.py <data dir> [variance kept, default 0.95]

Cruising episodes 0..31 fit it (standardisation, PCA, cruising ranges), the rest of the cruising episodes set each
group's normalisation (score 1 = their 99th percentile) and check it; the perturbed episodes (bar / cube hits) show
how the scores rise and settle after a hit. Writes data/robot/cruise.json.
"""
import json, sys
from pathlib import Path
import numpy as np

D = Path(sys.argv[1]); KEEP = float(sys.argv[2]) if len(sys.argv) > 2 else 0.95
OUT = Path(__file__).resolve().parents[1] / 'data/robot/cruise.json'
GROUPS = ['pelvisHeight', 'pelvisRotation', 'pelvisVelocity', 'pelvisAngvel', 'torso', 'armL', 'armR', 'legL', 'legR']
lay = json.loads((D / 'layout.json').read_text()); n = len(lay)
X = np.fromfile(D / 'features.bin', dtype='<f4').reshape(-1, n).astype(np.float64)
L = json.loads((D / 'labels.json').read_text())
kind = np.array([l['kind'] for l in L]); ep = np.array([l['ep'] for l in L]); t = np.array([l['t'] for l in L])
getup = np.array([bool(l.get('getup')) for l in L])
group = np.array([GROUPS.index(f['group']) for f in lay])
what = [f['what'].rstrip('0123456789') for f in lay]
cruise = kind == 'cruise'; train = cruise & (ep < 32); val = cruise & (ep >= 32)
print(f'{len(X)} samples x {n}: train {train.sum()}, validation {val.sum()}, perturbed {(~cruise).sum()}')

# standardisation, with a floor per kind (hinge off-axis rotation components never move while cruising)
floor = {'z': 0.01, 'tilt': 0.01, 'v': 0.05, 'w': 0.1, 'rot': 0.02, 'vel': 0.1, 'offset': 0.01}
mean = X[train].mean(0); std = np.maximum(X[train].std(0), [floor[w] for w in what])
Z = (X - mean) / std
# PCA on the cruising training set
U, S, Vt = np.linalg.svd(Z[train] - 0, full_matrices=False)
var = S ** 2 / (S ** 2).sum(); cum = np.cumsum(var); k = int(np.searchsorted(cum, KEEP) + 1)
P = Vt[:k]  # k x n
print(f'PCA: {k} of {n} components keep {cum[k - 1] * 100:.1f} % of the cruising variance (10: {cum[9] * 100:.0f} %, 20: {cum[19] * 100:.0f} %, 40: {cum[39] * 100:.0f} %)')
rng = np.percentile(np.abs(Z[train]), 99.9, axis=0)

def raw(Zs):
    R = Zs - (Zs @ P.T) @ P
    E = R ** 2 + np.maximum(0, np.abs(Zs) - rng) ** 2
    return np.stack([np.sqrt(E[:, group == g].mean(1)) for g in range(len(GROUPS))], 1)

norm = np.percentile(raw(Z[val]), 99, axis=0)
score = raw(Z) / norm
def pct(a, q): return np.percentile(a, q, axis=0)
print('\ncruising scores (1 = validation p99):   ' + ' '.join(f'{g[:12]:>12}' for g in GROUPS))
for name, m in [('train p50', train), ('train p99', train), ('val p50', val), ('val p99.9', val)]:
    q = 50 if 'p50' in name else (99 if 'p99' in name and '.9' not in name else 99.9)
    print(f'  {name:<36} ' + ' '.join(f'{v:12.2f}' for v in pct(score[m], q)))
pre = (~cruise) & (t < 0) & ~getup
print(f'  {"perturbed episodes before the hit p99":<36} ' + ' '.join(f'{v:12.2f}' for v in pct(score[pre], 99)))
print('\nafter a hit (median score, robot not in Get Up):')
for a, b in [(0, 0.3), (0.3, 0.7), (0.7, 1.5), (1.5, 3), (3, 6), (6, 9)]:
    m = (~cruise) & (t >= a) & (t < b) & ~getup
    print(f'  {a:>3}-{b:<3} s ({m.sum():5d})                   ' + ' '.join(f'{v:12.2f}' for v in pct(score[m], 50)))
# hand-off timing: first time all groups stay under 1 for 0.2 s after the hit (and after any Get Up), vs the
# current rule (1 s after it last became non-Get-Up, from the hit)
print('\nhand-off after a hit (from the first tick a group goes over 1.5): clean = every group < 1 for 6 ticks (0.2 s)')
res = []
for e in sorted(set(ep[~cruise])):
    m = (~cruise) & (ep == e) & (t >= 0); tt = t[m]; sc = score[m]; gu = getup[m]
    hit = np.nonzero((sc > 1.5).any(1) | gu)[0]  # the contact: the first tick the robot reacts (the bar takes a while to arrive)
    if not len(hit): res.append((kind[m][0], False, None, None)); continue
    h0 = hit[0]; tt = tt[h0:] - tt[h0]; sc = sc[h0:]; gu = gu[h0:]
    ok = (sc < 1).all(1) & ~gu
    run = 0; clean = None
    for i in range(len(tt)):
        run = run + 1 if ok[i] else 0
        if run >= 6: clean = tt[i]; break
    last_gu = tt[gu].max() if gu.any() else 0.0
    rule = last_gu + 1.0 + (1 / 30 if gu.any() else 0)
    res.append((kind[m][0], gu.any(), clean, rule))
for k_, fell in [('bar', True), ('bar', False), ('cube', True), ('cube', False)]:
    r = [x for x in res if x[0] == k_ and x[1] == fell and x[3] is not None]
    if not r: continue
    cl = [x[2] for x in r if x[2] is not None]
    print(f'  {k_} {"fell" if fell else "stayed up"}: {len(r)} hits · cruise rule {np.median(cl) if cl else float("nan"):.2f} s median'
          f' ({len(cl)}/{len(r)} within 8 s) · 1 s rule {np.median([x[3] for x in r]):.2f} s median')
print(f'  no reaction (missed or grazed): {sum(1 for x in res if x[3] is None)}')

OUT.write_text(json.dumps({
    'source': 'tools/fit_cruise.py on tools/cruise_data.mjs output', 'groups': GROUPS, 'k': k, 'variance': round(float(cum[k - 1]), 4),
    'layout': lay, 'group': group.tolist(),
    'mean': np.round(mean, 6).tolist(), 'std': np.round(std, 6).tolist(), 'range': np.round(rng, 4).tolist(),
    'P': np.round(P.ravel(), 6).tolist(), 'norm': np.round(norm, 5).tolist(),
    'samples': {'train': int(train.sum()), 'validation': int(val.sum()), 'perturbed': int((~cruise).sum())}}))
print(f'\nwrote {OUT} ({OUT.stat().st_size // 1024} KB)')
