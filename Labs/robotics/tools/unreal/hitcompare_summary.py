# the Unreal capture (Saved/Diagnostics/HitCompare20261111/capture.json): the same measures as tests/hitreaction.cjs
import json, sys, math
d = json.load(open(sys.argv[1])); rows = d['rows']
print('reason', d['reason'], 'rows', len(rows), 'error', (d.get('error') or '')[:300])
names = list(rows[0]['agents'].keys()); print('agents', names)
B = ['pelvis', 'spine_05', 'head', 'hand_l', 'hand_r']
for an in names:
    lat = [r['agents'][an]['vars'].get('last attack #') for r in rows]
    starts = [i for i in range(1, len(rows)) if lat[i] != lat[i - 1] and lat[i - 1] is not None]
    if not starts: continue
    print(f'{an}: {len(starts)} hits at ticks', [rows[i]['tick'] for i in starts][:20])
    def dev(r, b):
        a = r['agents'][an]; v = a['visible'].get(b); p = a['physical'].get(b)
        return math.dist(v[:3], p[:3]) if v and p else None
    res = {b: [] for b in B}; pel = []
    for s in starts:
        w = rows[s:s + 90]
        for b in B:
            dd = [dev(r, b) for r in w]; dd = [x for x in dd if x is not None]
            if not dd: continue
            pk = max(dd); at = dd.index(pk)
            back = next((i for i in range(at + 1, len(dd)) if dd[i] < 3), 90)
            reb = sum(1 for i in range(at + 2, len(dd) - 1) if dd[i] > 2 and dd[i] > dd[i - 1] and dd[i] >= dd[i + 1] and dd[i] > dd[i - 2])
            res[b].append((pk, back, reb))
        if len(w) > 30:
            v0 = w[0]['agents'][an]['visible'].get('pelvis'); v1 = w[30]['agents'][an]['visible'].get('pelvis')
            if v0 and v1: pel.append(math.hypot(v1[0] - v0[0], v1[1] - v0[1]))
    for b in B:
        x = res[b]
        if x: print(f'  {b:8s} peak {sum(a for a,_,_ in x)/len(x):.1f} cm · back under 3 cm after {sum(c for _,c,_ in x)/len(x):.1f} ticks · rebounds {sum(r for *_,r in x)/len(x):.2f}')
    if pel: print(f'  NN pelvis moved {sum(pel)/len(pel):.1f} cm in 0.5 s after the hit')
    # steady state before the first hit
    pre = [dev(r, 'head') for r in rows[max(0, starts[0] - 60):starts[0]]]
    pre = [x for x in pre if x is not None]
    if pre: print(f'  before the first hit: head off target mean {sum(pre)/len(pre):.2f} cm')
# feet over the 45 ticks after each hit (the NN pose shown): slide while within 0.5 cm of the lowest height, steps (1.5 cm lifts)
for an in names:
    lat = [r['agents'][an]['vars'].get('last attack #') for r in rows]
    starts = [i for i in range(1, len(rows)) if lat[i] != lat[i - 1] and lat[i - 1] is not None]
    if not starts: continue
    sl, st = [], []
    for s in starts:
        tot_s, tot_l = 0, 0
        for f in ['foot_l', 'foot_r']:
            w = [r['agents'][an]['visible'][f] for r in rows[s:s + 45]]; lo = min(p[2] for p in w); up = False
            for i in range(1, len(w)):
                if w[i][2] < lo + 0.5 and w[i - 1][2] < lo + 0.5: tot_s += math.hypot(w[i][0] - w[i - 1][0], w[i][1] - w[i - 1][1])
                if not up and w[i][2] > lo + 1.5: tot_l += 1; up = True
                elif up and w[i][2] < lo + 0.5: up = False
        sl.append(tot_s); st.append(tot_l)
    print(f'  {an} feet in the 0.75 s after a hit: planted slide {sum(sl)/len(sl):.1f} cm, steps {sum(st)/len(st):.2f}')
