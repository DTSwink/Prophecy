import json, sys, math
d = json.load(open(sys.argv[1])); rows = d['rows']; AA = "attacker's attack"; an = 'BP_ProphecyManualPoseAgent_C_3'
lat = [r['agents'][an]['vars'].get('last attack #') for r in rows]
starts = [i for i in range(1, len(rows)) if lat[i] != lat[i - 1]]
B = ['pelvis', 'spine_03', 'spine_05', 'head', 'hand_l', 'hand_r']
for s in starts[int(sys.argv[2]):int(sys.argv[3])]:
    v = rows[s]['agents'][an]['vars']
    print(f"--- hit at tick {rows[s]['tick']}: {v['aggressor body']} -> {v['victim body']} ({v[AA]}) diff {v['attack diff velocity']}")
    p0 = rows[s - 1]['agents'][an]['physical']['pelvis']; v0 = rows[s - 1]['agents'][an]['visible']['pelvis']
    for k in range(-2, 60, 3):
        r = rows[s + k]['agents'][an]; ph, vi = r['physical'], r['visible']
        dv = ' '.join(f"{math.dist(vi[b][:3], ph[b][:3]):5.1f}" for b in B)
        print(f"  {k:3d}  dev {dv}  phys pelvis moved {math.dist(ph['pelvis'][:2], p0[:2]):5.1f}  vis pelvis moved {math.dist(vi['pelvis'][:2], v0[:2]):5.1f}  spine_05 w {math.hypot(*ph['spine_05'][10:13]):5.2f}")
print('=== per hit: victim body, peaks pelvis spine_03 spine_05 head hand_l hand_r (cm), head back under 5 cm (ticks)')
for s in starts:
    v = rows[s]['agents'][an]['vars']; w = rows[s:s + 90]
    pk = []
    for b in B:
        dd = [math.dist(r['agents'][an]['visible'][b][:3], r['agents'][an]['physical'][b][:3]) for r in w]
        pk.append(max(dd))
    hd = [math.dist(r['agents'][an]['visible']['head'][:3], r['agents'][an]['physical']['head'][:3]) for r in w]
    at = hd.index(max(hd)); back = next((i for i in range(at, len(hd)) if hd[i] < 5), 90)
    print(f"  {rows[s]['tick']:5d} {v['aggressor body']:>10s} -> {v['victim body']:<11s} " + ' '.join(f'{x:5.1f}' for x in pk) + f'  head<5cm at {back}')
