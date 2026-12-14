# Unreal: the attacker's left hand after each hookL contact: height above its feet (NN visible / physical), its
# horizontal distance to the victim's pelvis, the pelvis-pelvis distance, and the attacker's own attack variable
import json, sys, numpy as np
d = json.load(open(sys.argv[1], encoding='utf-8')); rows = d['rows']
A, V = 'BP_ProphecyManualPoseAgent_C_0', 'BP_ProphecyManualPoseAgent_C_3'
ti = {r['tick']: i for i, r in enumerate(rows)}
hits = [int(x) for x in sys.argv[2].split(',')]
acc = {}
for h in hits:
    i0 = ti[h]
    for k in range(-4, 61, 4):
        if i0 + k >= len(rows): continue
        r = rows[i0 + k]; a = r['agents'][A]; v = r['agents'][V]
        feet = min(a['physical']['foot_l'][2], a['physical']['foot_r'][2])
        hv, hp = np.array(a['visible']['hand_l'][:3]), np.array(a['physical']['hand_l'][:3])
        vp = np.array(v['physical']['pelvis'][:3]); ap = np.array(a['physical']['pelvis'][:3])
        acc.setdefault(k, []).append([hv[2] - feet, hp[2] - feet, np.hypot(*(hp - vp)[:2]), np.hypot(*(ap - vp)[:2]), np.linalg.norm(hp - hv)])
print('frame  NN height  phys height  hand->victim pelvis  pelvis-pelvis  phys off NN   (cm, mean over hits)')
for k in sorted(acc):
    m = np.array(acc[k]).mean(0); print(f'{k:4d}   {m[0]:7.1f}   {m[1]:9.1f}   {m[2]:15.1f}   {m[3]:12.1f}   {m[4]:9.1f}')
