# Unreal: the hook at contact: attacker hand_l physical speed (frames -4..+4), the BP's attack diff velocity at the hit
import json, sys, numpy as np
d = json.load(open(sys.argv[1], encoding='utf-8')); rows = d['rows']
A, V = 'BP_ProphecyManualPoseAgent_C_0', 'BP_ProphecyManualPoseAgent_C_3'
lat = [r['agents'][V]['vars'].get('last attack #') for r in rows]
starts = [i for i in range(1, len(rows)) if lat[i] != lat[i - 1] and lat[i - 1] is not None]
sp = {k: [] for k in range(-6, 7, 2)}; diff = []; head = {k: [] for k in range(-6, 7, 2)}
for s in starts:
    dv = rows[s]['agents'][V]['vars'].get('attack diff velocity')
    if isinstance(dv, list): diff.append(np.linalg.norm(dv) / 100)
    for k in sp:
        a = rows[s + k]['agents'][A]['physical']['hand_l']; sp[k].append(np.linalg.norm(a[7:10]) / 100)
        v = rows[s + k]['agents'][V]['physical']['head']; head[k].append(np.linalg.norm(v[7:10]) / 100)
print('Unreal attacker hand_l speed (m/s) by frame from contact:', {k: round(float(np.mean(v)), 2) for k, v in sp.items()})
print('Unreal victim head speed (m/s):', {k: round(float(np.mean(v)), 2) for k, v in head.items()})
print('attack diff velocity at the hit (m/s): mean', round(float(np.mean(diff)), 2), 'per hit', [round(x, 1) for x in diff])
