# Unreal capture: the victim's blade vs the attacker's left hand / forearm around each hit, and the blade's grip
import json, sys, numpy as np
c = json.load(open(sys.argv[1], encoding='utf-8')); rows = c['rows']
A, V = 'BP_ProphecyManualPoseAgent_C_0', 'BP_ProphecyManualPoseAgent_C_3'
def qrot(q, v):
    x, y, z, w = q; u = np.array([x, y, z]); v = np.array(v, float); return v + 2 * np.cross(u, np.cross(u, v) + w * v)
def qinv(q): return [-q[0], -q[1], -q[2], q[3]]
def qmul(a, b):
    ax, ay, az, aw = a; bx, by, bz, bw = b
    return [aw*bx+ax*bw+ay*bz-az*by, aw*by-ax*bz+ay*bw+az*bx, aw*bz+ax*by-ay*bx+az*bw, aw*bw-ax*bx-ay*by-az*bz]
S = 1.311941
def blade(r):
    sa = r['agents'][V].get('swordActor')
    if not sa: return None
    P, q = np.array(sa[:3]), sa[3:7]
    return P + qrot(q, [0, 0, -10.18 * S]), P + qrot(q, [0, 0, 76.29 * S])
def segdist(p, a, b):
    ab = b - a; t = np.clip((p - a) @ ab / (ab @ ab), 0, 1); return np.linalg.norm(p - (a + t * ab)), t
# grip check: the sword actor in the victim's hand_r body frame over the run (should be constant)
rel = []
for r in rows[::50]:
    v = r['agents'][V]; sa = v.get('swordActor'); h = v['physical'].get('hand_r')
    if sa and h:
        p = qrot(qinv(h[3:7]), np.array(sa[:3]) - np.array(h[:3])); rel.append(p.round(1))
print('sword actor in hand_r body frame (cm), every 50 ticks:'); print(np.array(rel))
hits = [114, 198, 249, 309, 378, 438, 498, 558, 618, 678, 722, 1038, 1098, 1149]
ti = {r['tick']: i for i, r in enumerate(rows)}
for h in hits:
    i0 = ti.get(h); out = []
    for k in range(-8, 3):
        r = rows[i0 + k]; bl = blade(r); a = r['agents'][A]['physical']; v = r['agents'][V]['physical']
        hl = np.array(a['hand_l'][:3]); la = np.array(a['lowerarm_l'][:3])
        db, t = segdist(hl, *bl); dbl, _ = segdist(la, *bl)
        dh = np.linalg.norm(hl - np.array(v['hand_r'][:3])); dn = np.linalg.norm(hl - np.array(v['neck_02'][:3]))
        out.append(f"{k:+d}: blade {db:5.1f}(t{t:.2f}) fa-blade {dbl:5.1f} handR {dh:5.1f} neck {dn:5.1f}")
    print(f'--- hit {h} ({rows[i0]["agents"][V]["vars"].get("aggressor body")} -> {rows[i0]["agents"][V]["vars"].get("victim body")})')
    print('   ' + '\n   '.join(out[::2]))
