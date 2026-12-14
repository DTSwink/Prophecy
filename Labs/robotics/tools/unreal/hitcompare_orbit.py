import json, sys, numpy as np
d = json.load(open(sys.argv[1], encoding='utf-8')); rows = d['rows']
A, V = 'BP_ProphecyManualPoseAgent_C_0', 'BP_ProphecyManualPoseAgent_C_3'
def qrot(q, v):
    x, y, z, w = q; u = np.array([x, y, z]); v = np.array(v, float); return v + 2 * np.cross(u, np.cross(u, v) + w * v)
line = []
for i in range(0, 1200, 30):
    r = rows[i]; v = r['agents'][V]['physical']; a = r['agents'][A]['physical']
    ax = qrot(v['pelvis'][3:7], [0, 1, 0]); yaw = np.degrees(np.arctan2(ax[1], ax[0]))
    toA = np.array(a['pelvis'][:2]) - np.array(v['pelvis'][:2]); dirA = np.degrees(np.arctan2(toA[1], toA[0]))
    line.append(f"{r['tick']}:{yaw:.0f}/{dirA:.0f}/{np.hypot(*toA):.0f}")
print('tick: victim pelvis heading / direction to attacker (deg) / distance (cm)')
for k in range(0, len(line), 8): print('  '.join(line[k:k + 8]))
