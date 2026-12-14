# Unreal steps / planted slide after a hit (hitcompare_summary.py's rule), per victim body
import json, sys, math
d = json.load(open(sys.argv[1], encoding='utf-8')); rows = d['rows']; V = 'BP_ProphecyManualPoseAgent_C_3'
lat = [r['agents'][V]['vars'].get('last attack #') for r in rows]
starts = [i for i in range(1, len(rows)) if lat[i] != lat[i - 1] and lat[i - 1] is not None]
by = {}
for s in starts:
    tot_s, tot_l = 0, 0
    for f in ['foot_l', 'foot_r']:
        w = [r['agents'][V]['visible'][f] for r in rows[s:s + 45]]; lo = min(p[2] for p in w); up = False
        for i in range(1, len(w)):
            if w[i][2] < lo + 0.5 and w[i - 1][2] < lo + 0.5: tot_s += math.hypot(w[i][0] - w[i - 1][0], w[i][1] - w[i - 1][1])
            if not up and w[i][2] > lo + 1.5: tot_l += 1; up = True
            elif up and w[i][2] < lo + 0.5: up = False
    by.setdefault(rows[s]['agents'][V]['vars'].get('victim body'), []).append((tot_s, tot_l))
for k, v in by.items(): print(f'{k:9} {len(v):2d} hits: slide {sum(a for a, _ in v) / len(v):.1f} cm, steps {sum(b for _, b in v) / len(v):.2f}')
