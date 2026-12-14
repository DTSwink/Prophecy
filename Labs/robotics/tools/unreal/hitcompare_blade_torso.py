# Unreal: the victim's blade (guard 5 cm -> tip) vs the attacker's torso points (pelvis, spine_02, spine_04 body origins)
import json, sys, numpy as np
d = json.load(open(sys.argv[1], encoding='utf-8')); A, V = 'BP_ProphecyManualPoseAgent_C_0', 'BP_ProphecyManualPoseAgent_C_3'
def qrot(q, v):
    x, y, z, w = q; u = np.array([x, y, z]); v = np.array(v, float); return v + 2 * np.cross(u, np.cross(u, v) + w * v)
S = 1.311941; res = {k: [] for k in ['pelvis', 'spine_02', 'spine_04']}
for r in d['rows']:
    sa = r['agents'][V].get('swordActor'); a = r['agents'][A]['physical']
    if not sa: continue
    P, q = np.array(sa[:3]), sa[3:7]; b0, b1 = P + qrot(q, [0, 0, 5 * S]), P + qrot(q, [0, 0, 76.29 * S]); ab = b1 - b0
    for k in res:
        x = np.array(a[k][:3]); t = np.clip((x - b0) @ ab / (ab @ ab), 0, 1); res[k].append(np.linalg.norm(x - (b0 + t * ab)))
for k, v in res.items():
    v = np.array(v); print(f'{k:9} min {v.min():5.1f} cm · ticks under 12 cm {int((v < 12).sum())} · under 18 cm {int((v < 18).sum())} (of {len(v)})')
