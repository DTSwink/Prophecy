"""Robot -> NN hand-back root placement table (lab/robotics, Options > Robot to NN root from animations).

Reads Labs/OmniLocomotionViewer/data.json (the 26 UE Game Animation Sample omni loops, M_Neutral_Walk/Run_Loop_*,
root + bones in component space, cm, 60 Hz, best loop cut per clip). Per clip, over its loop cut: the mean root
velocity and the mean pelvis-minus-root offset (horizontal), both in the root's facing frame (forward = the mesh +Y,
left = from thigh_r to thigh_l). Per gait, these are interpolated by travel direction into 16 bins (22.5 deg,
bin 0 = forward, counter-clockwise towards left), clips at the same direction averaged.

Idle has no clip in that file: its offset is the lab NN's own idle (trained on M_Neutral_Stand_Idle_Loop), pelvis
minus root averaged over 2 s of steady idle (-1.91 cm forward, +3.06 cm left), measured in node with js/runtime.js.

Output data/robot/rootoffset.json, metres and m/s: { bins, idle: [f, l], walk|run: { speed: [16], offset: [[f, l] x16] } }.
Usage: python tools/export_rootoffset.py <data.json> [out.json]
"""
import json, math, sys

IDLE = [-0.0191, 0.0306]
BINS = 16


def qrot(q, v):
    x, y, z, w = q
    t = [2 * (y * v[2] - z * v[1]), 2 * (z * v[0] - x * v[2]), 2 * (x * v[1] - y * v[0])]
    return [v[0] + w * t[0] + (y * t[2] - z * t[1]), v[1] + w * t[1] + (z * t[0] - x * t[2]), v[2] + w * t[2] + (x * t[1] - y * t[0])]


def main(src, out):
    d = json.load(open(src))
    names = d['names']
    ip, il, ir = names.index('pelvis'), names.index('thigh_l'), names.index('thigh_r')
    samples = {'walk': [], 'run': []}
    for c in d['clips']:
        a, b = c['cut']['start'], c['cut']['end']
        F = c['frames']
        off = [0.0, 0.0]; lat = [0.0, 0.0]; n = 0
        for f in F[a:b]:
            r = f[0]; q = r[3:]; iq = [-q[0], -q[1], -q[2], q[3]]
            l = qrot(iq, [f[ip][k] - r[k] for k in range(3)])
            t = qrot(iq, [f[il][k] - f[ir][k] for k in range(3)])
            off[0] += l[0]; off[1] += l[1]; lat[0] += t[0]; lat[1] += t[1]; n += 1
        off = [x / n for x in off]
        q = F[a][0][3:]
        assert all(abs(F[i][0][3 + k] - q[k]) < 1e-4 for i in range(a, b + 1) for k in range(4)), 'root turns'
        dv = [(F[b][0][k] - F[a][0][k]) / ((b - a) / d['fps']) for k in range(2)]
        dv = qrot([-q[0], -q[1], -q[2], q[3]], dv + [0])
        # facing frame: forward = +Y, left = sign of the thigh axis along X
        sx = 1 if lat[0] > 0 else -1
        v = [dv[1] / 100, sx * dv[0] / 100]; o = [off[1] / 100, sx * off[0] / 100]
        samples[c['gait']].append({'id': c['id'], 'ang': math.atan2(v[1], v[0]), 'speed': math.hypot(*v), 'off': o})
    res = {'source': 'Labs/OmniLocomotionViewer/data.json (UE GASP M_Neutral omni loops, loop cuts)', 'bins': BINS, 'idle': IDLE}
    for g, S in samples.items():
        # merge clips at the same direction (within 5 deg)
        S.sort(key=lambda s: s['ang']); groups = []
        for s in S:
            if groups and abs(s['ang'] - groups[-1][-1]['ang']) < math.radians(5): groups[-1].append(s)
            else: groups.append([s])
        if len(groups) > 1 and abs(groups[0][0]['ang'] + 2 * math.pi - groups[-1][-1]['ang']) < math.radians(5):
            groups[0] += groups.pop()
        pts = []
        for G in groups:
            cx = sum(math.cos(s['ang']) for s in G); cy = sum(math.sin(s['ang']) for s in G)
            pts.append((math.atan2(cy, cx), sum(s['speed'] for s in G) / len(G), [sum(s['off'][k] for s in G) / len(G) for k in range(2)], [s['id'] for s in G]))
        pts.sort(key=lambda p: p[0])
        speed, offset = [], []
        for i in range(BINS):
            th = math.atan2(math.sin(i * 2 * math.pi / BINS), math.cos(i * 2 * math.pi / BINS))
            j = max(k for k in range(-1, len(pts)) if k < 0 or pts[k][0] <= th) if th >= pts[0][0] else -1
            A, Bp = pts[j], pts[(j + 1) % len(pts)]
            span = (Bp[0] - A[0]) % (2 * math.pi) or 2 * math.pi
            u = ((th - A[0]) % (2 * math.pi)) / span
            speed.append(round(A[1] + (Bp[1] - A[1]) * u, 4))
            offset.append([round(A[2][k] + (Bp[2][k] - A[2][k]) * u, 4) for k in range(2)])
        res[g] = {'speed': speed, 'offset': offset,
                  'clips': [{'deg': round(math.degrees(p[0]), 1), 'speed': round(p[1], 3), 'offset': [round(x, 4) for x in p[2]], 'ids': p[3]} for p in pts]}
    json.dump(res, open(out, 'w'), indent=1)
    for g in ('walk', 'run'):
        for p in res[g]['clips']: print(g, p)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else 'data/robot/rootoffset.json')
