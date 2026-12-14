# Unreal capture: closest approach of the attacker's arm / thigh segments to the victim's blade axis, per tick.
# Blade: the sword actor root + z (mesh units -10..76, scaled 1.312). Arm segments: bone origins (lowerarm_l->hand_l,
# upperarm_l->lowerarm_l, thigh_l->calf_l). A distance well under (limb radius + blade half thickness ~5-8 cm) for
# several ticks = the limb passes through the blade volume = no collision between them.
import json, sys, numpy as np
d = json.load(open(sys.argv[1], encoding='utf-8')); A, V = 'BP_ProphecyManualPoseAgent_C_0', 'BP_ProphecyManualPoseAgent_C_3'
def qrot(q, v):
    x, y, z, w = q; u = np.array([x, y, z]); v = np.array(v, float); return v + 2 * np.cross(u, np.cross(u, v) + w * v)
def segseg(p1, q1, p2, q2):
    best = 1e9
    for t in np.linspace(0, 1, 21):
        a = p1 + t * (q1 - p1); ab = q2 - p2; s = np.clip((a - p2) @ ab / (ab @ ab), 0, 1); best = min(best, np.linalg.norm(a - (p2 + s * ab)))
    return best
S = 1.311941
segs = {'forearm_l': ('lowerarm_l', 'hand_l'), 'upperarm_l': ('upperarm_l', 'lowerarm_l'), 'thigh_l': ('thigh_l', 'calf_l'), 'hand_l(+10cm)': None}
counts = {k: [] for k in segs}
for r in d['rows']:
    sa = r['agents'][V].get('swordActor'); a = r['agents'][A]['physical']
    if not sa: continue
    P, q = np.array(sa[:3]), sa[3:7]; b0, b1 = P + qrot(q, [0, 0, 5 * S]), P + qrot(q, [0, 0, 76.29 * S])  # from the guard to the tip
    for k, s in segs.items():
        if s is None:
            hl = np.array(a['hand_l'][:3]); fa = hl - np.array(a['lowerarm_l'][:3]); e = hl + fa / np.linalg.norm(fa) * 10
            dd = segseg(hl, e, b0, b1)
        else: dd = segseg(np.array(a[s[0]][:3]), np.array(a[s[1]][:3]), b0, b1)
        counts[k].append((r['tick'], dd))
for k, v in counts.items():
    ds = np.array([x[1] for x in v]); ticks = [x[0] for x in v if x[1] < 3]
    print(f'{k:14} min {ds.min():5.1f} cm · ticks under 3 cm {int((ds < 3).sum()):4d} · under 6 cm {int((ds < 6).sum()):4d} · first under 3 at {ticks[:8]}')
