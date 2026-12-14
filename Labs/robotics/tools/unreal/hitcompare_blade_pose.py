import json, sys, numpy as np
d = json.load(open(sys.argv[1], encoding='utf-8')); V = 'BP_ProphecyManualPoseAgent_C_3'
def qrot(q, v):
    x, y, z, w = q; u = np.array([x, y, z]); v = np.array(v, float); return v + 2 * np.cross(u, np.cross(u, v) + w * v)
ang = lambda a, b: np.degrees(np.arccos(np.clip(a @ b / np.linalg.norm(a) / np.linalg.norm(b), -1, 1)))
out = []
for r in d['rows'][20:100]:
    a = r['agents'][V]; p = a['physical']; sa = a['swordActor']
    hr, la, pel = (np.array(p[k][:3]) for k in ('hand_r', 'lowerarm_r', 'pelvis'))
    bd = qrot(sa[3:7], [0, 0, 1]); fa = hr - la; ph = hr - pel; ph[2] = 0; bh = bd.copy(); bh[2] = 0
    out.append([ang(bd, fa), np.degrees(np.arcsin(bd[2])), ang(bh, ph), np.linalg.norm(hr - pel), hr[2] - pel[2]])
o = np.array(out); print('UE  blade-forearm %.0f deg, elevation %.0f deg, blade vs pelvis->hand (flat) %.0f deg, hand from pelvis %.0f cm, hand above pelvis %.0f cm' % tuple(o.mean(0)))
