"""Export the game's sword for the MiniLab: Sword_GL01 (AgentSim/data/export/sword_Sword_GL01.fbx) placed in the
hand_r bone frame with BP_ProphecyManualPoseAgent's SwordGripTransform (its SwordHandSocket is hand_r).

    PROPHECY=<Prophecy project> python3 tools/export_sword.py

Writes data/sword.json: positions in hand_r's policy-local frame (metres, Unreal local with Y negated, like the
contract's body shapes), triangle indices. The FBX is Unreal's export (Z up, Y negated, cm).
"""
import json, os, re
from pathlib import Path
from fbx_binary import parse, find

ROOT = Path(os.environ.get('PROPHECY') or Path(__file__).resolve().parents[3])  # the Prophecy project (sources)
FBX = ROOT / 'AgentSim/data/export/sword_Sword_GL01.fbx'
CDO = ROOT / 'AgentSim/data/export/BP_ProphecyManualPoseAgent_CDO.t3d'
OUT = Path(__file__).resolve().parents[1] / 'data/sword.json'

text = CDO.read_text(errors='replace')
assert 'SwordHandSocket="hand_r"' in text
m = re.search(r'SwordGripTransform=\(Rotation=\(X=([-\d.e]+),Y=([-\d.e]+),Z=([-\d.e]+),W=([-\d.e]+)\),Translation=\(X=([-\d.e]+),Y=([-\d.e]+),Z=([-\d.e]+)\),Scale3D=\(X=([-\d.e]+),Y=([-\d.e]+),Z=([-\d.e]+)\)\)', text)
g = [float(x) for x in m.groups()]
q, t, s = g[0:4], g[4:7], g[7:10]
n = sum(x * x for x in q) ** 0.5; q = [x / n for x in q]  # the export rounds to 6 decimals

def rotate(q, v):  # FQuat::RotateVector
    u, w = q[:3], q[3]
    cr = lambda a, b: [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
    tt = [2 * x for x in cr(u, v)]
    c2 = cr(u, tt)
    return [v[i] + w * tt[i] + c2[i] for i in range(3)]

geo = next(find(parse(FBX), 'Geometry'))
verts = next(find(geo[2], 'Vertices'))[1][0]
poly = next(find(geo[2], 'PolygonVertexIndex'))[1][0]
pos = []
for i in range(0, len(verts), 3):
    pu = [verts[i], -verts[i + 1], verts[i + 2]]                          # FBX -> Unreal mesh local
    h = rotate(q, [pu[0] * s[0], pu[1] * s[1], pu[2] * s[2]])             # FTransform: rotate(scale * p) + translation
    h = [h[k] + t[k] for k in range(3)]                                   # hand_r local, Unreal, cm
    pos += [round(h[0] / 100, 5), round(-h[1] / 100, 5), round(h[2] / 100, 5)]  # policy local, metres
tris, face = [], []
for k in poly:
    if k < 0: face.append(~k); tris += [x for j in range(1, len(face) - 1) for x in (face[0], face[j], face[j + 1])]; face = []
    else: face.append(k)
OUT.write_text(json.dumps({'source': 'Sword_GL01 + SwordGripTransform on hand_r', 'grip': {'rotation': q, 'translation_cm': t, 'scale': s},
                           'positions': pos, 'indices': tris}, separators=(',', ':')))
print(OUT, len(pos) // 3, 'vertices', len(tris) // 3, 'triangles')
