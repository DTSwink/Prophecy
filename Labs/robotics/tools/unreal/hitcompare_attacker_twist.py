# Unreal capture: the attacker's left arm rotation around and after each hook (hand_l, lowerarm_l):
#   NN pose angular speed (from visible rotations, deg/s), physical angular speed (deg/s), physical vs NN angle (deg)
#   and "flips": ticks where the physical body turns more than 60 deg in one tick.
# python hitcompare_attacker_twist.py <capture.json>
import json, sys, numpy as np
d = json.load(open(sys.argv[1], encoding='utf-8')); rows = d['rows']
A, V = 'BP_ProphecyManualPoseAgent_C_0', 'BP_ProphecyManualPoseAgent_C_3'
def qang(a, b):  # angle between two rotations (deg)
    dot = abs(float(np.dot(a, b))); return np.degrees(2 * np.arccos(min(1.0, dot)))
lat = [r['agents'][V]['vars'].get('last attack #') for r in rows]
hits = [i for i in range(1, len(rows)) if lat[i] != lat[i - 1] and lat[i - 1] is not None]
W = [(-10, 0), (0, 10), (10, 20), (20, 40), (40, 60)]
for bone in ['hand_l', 'lowerarm_l']:
    acc = {w: [[], [], []] for w in W}; flips = 0; flipTicks = []
    for i in range(2, len(rows)):
        a, b = rows[i]['agents'][A], rows[i - 1]['agents'][A]
        if qang(np.array(a['physical'][bone][3:7]), np.array(b['physical'][bone][3:7])) > 60: flips += 1; flipTicks.append(rows[i]['tick'])
    for h in hits:
        for w in W:
            for k in range(*w):
                i = h + k
                if i < 1 or i >= len(rows): continue
                a, b = rows[i]['agents'][A], rows[i - 1]['agents'][A]
                nn = qang(np.array(a['visible'][bone][3:7]), np.array(b['visible'][bone][3:7])) * 60
                ph = np.degrees(np.linalg.norm(a['physical'][bone][10:13]))
                err = qang(np.array(a['physical'][bone][3:7]), np.array(a['visible'][bone][3:7]))
                acc[w][0].append(nn); acc[w][1].append(ph); acc[w][2].append(err)
    print(f'Unreal attacker {bone}: windows (ticks from the hit) ' + '  '.join(f'{a}..{c}' for a, c in W))
    for j, n in enumerate(['NN angular speed deg/s (median)', 'physical angular speed (median)', 'physical vs NN angle deg (median)']):
        print(f'  {n:36}' + '  '.join(f'{np.median(acc[w][j]):7.0f}' for w in W))
    for j, n in enumerate(['NN angular speed deg/s (p95)', 'physical angular speed (p95)', 'physical vs NN angle deg (p95)']):
        print(f'  {n:36}' + '  '.join(f'{np.percentile(acc[w][j], 95):7.0f}' for w in W))
    print(f'  ticks with a >60 deg physical turn: {flips} of {len(rows)} {flipTicks[:10]}')
