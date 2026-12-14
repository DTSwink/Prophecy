# Mean deviation (physical body to its target, cm) in windows after each hit, Unreal capture vs a lab dump
# (tests/hitreaction.cjs DUMP). python curves.py <capture.json> <lab dump.json>
import json, sys, math, numpy as np
B = ['pelvis', 'spine_05', 'head', 'hand_l', 'hand_r']; W = [(0, 5), (5, 10), (10, 20), (20, 30), (30, 45), (45, 60), (60, 90)]
def table(name, series):  # series: list of per-hit arrays [frames][bones]
    print(name)
    for j, b in enumerate(B):
        cells = []
        for a, c in W:
            v = [s[k][j] for s in series for k in range(a, min(c, len(s)))]; cells.append(f'{np.mean(v):5.1f}')
        print(f'  {b:9}' + ' '.join(cells))
d = json.load(open(sys.argv[1], encoding='utf-8')); rows = d['rows']; V = 'BP_ProphecyManualPoseAgent_C_3'
lat = [r['agents'][V]['vars'].get('last attack #') for r in rows]
starts = [i for i in range(1, len(rows)) if lat[i] != lat[i - 1] and lat[i - 1] is not None and (len(sys.argv) < 4 or rows[i]['agents'][V]['vars'].get('victim body') == sys.argv[3])]
def dev(r, b): a = r['agents'][V]; return math.dist(a['visible'][b][:3], a['physical'][b][:3])
ue = [[[dev(r, b) for b in B] for r in rows[s:s + 90]] for s in starts if s + 90 <= len(rows)]
L = json.load(open(sys.argv[2], encoding='utf-8')); L = [x for x in L]
ls = [i for i in range(1, len(L)) if L[i]['ev'] > L[i - 1]['ev']]
lab = [[x['d'][:5] for x in L[s:s + 90]] for s in ls if s + 90 <= len(L)]
print('windows (frames after the hit):', ' '.join(f'{a}-{c}' for a, c in W))
table(f'Unreal ({len(ue)} hits)', ue); table(f'lab ({len(lab)} hits)', lab)

