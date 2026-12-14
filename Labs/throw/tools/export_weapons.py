"""Export the two thrown weapons for lab/throw: the game's sword (A_Sword) and the Imperial Spear (A_Spear).

    PROPHECY=<Prophecy project> python3 tools/export_weapons.py

Writes data/weapons.json (dimensions, masses, collision hulls, where each mesh sits in weapons.bin) and
data/weapons.bin (float32 positions, uint32 triangle indices, uint8 per-triangle colours).

Each weapon's local frame is its Unreal component frame, scale applied, in metres: origin at the component pivot,
+Z along the blade toward the tip. The game's cut code measures everything from there (`hilt half length` along +Z
is the blade root, the tip is `blade length` further).

- Sword: Sword_GL01 with A_Sword's component scale (0.837727, 0.766194, 1.311941). The render mesh is MiniLab's own
  data/sword.json with the agent's SwordGripTransform taken back out (that file is the same mesh, placed in hand_r);
  collision: Sword_GL01's six authored convex elements (Saved/AgentSimExport/batch2b/BodySetup_Sword_GL01.t3d).
  Policy-local like the rest of the MiniLab: Unreal local with Y negated. Mass 1 kg (the agent's Sword Mass Kg).
  Cut fields from A_Sword's defaults (Saved/Diagnostics/SpearPike20261030/inspect.json): blade length 85.000932 cm,
  hilt half length 15 cm, blade half width 2.779678 cm.
- Spear: the Throw Lab's prepared Imperial Spear (Labs/ThrowLab/data/objects.json: SM_ImperialSpear, 17 UCX hulls,
  per-triangle BaseColor), with the Big Throw scale A_Spear stores on its mesh (0.86234, 0.88349, 0.76192); Throw
  Lab geometry frame (breadth along X, as the docs say for the imported mesh). Mass 1.2 kg. Cut fields from
  A_Spear's defaults (Saved/Diagnostics/SpearPike20261030/defaults.json): blade length 35.783852 cm, hilt half length
  52.796990 cm, blade half width 4.686604 cm, Pike Target Thickness 15 cm, tag Prophecy.Spear.PassThrough.
"""
import json, os, re, struct
from pathlib import Path

ROOT = Path(os.environ.get('PROPHECY') or r'C:\Users\singerie\Documents\Unreal Projects\Prophecy')
HERE = Path(__file__).resolve().parents[1]
OUT_JSON, OUT_BIN = HERE / 'data/weapons.json', HERE / 'data/weapons.bin'

def qrot(q, v):  # FQuat::RotateVector
    u, w = q[:3], q[3]
    cr = lambda a, b: [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
    t = [2 * x for x in cr(u, v)]; c2 = cr(u, t)
    return [v[i] + w * t[i] + c2[i] for i in range(3)]

blob = bytearray()
def put(fmt, values):
    while len(blob) % 4: blob.append(0)
    off = len(blob); blob.extend(struct.pack('<%d%s' % (len(values), fmt), *values)); return off

# ---- sword
sj = json.loads((HERE / 'data/sword.json').read_text())
g = sj['grip']; q, t = g['rotation'], g['translation_cm']
qi = [-q[0], -q[1], -q[2], q[3]]
SCALE_SWORD = [0.837727, 0.766194, 1.311941]
pos = []
for i in range(0, len(sj['positions']), 3):
    x, y, z = sj['positions'][i:i + 3]
    h = [x * 100 - t[0], -y * 100 - t[1], z * 100 - t[2]]   # hand_r local, Unreal, cm, minus the grip translation
    m = qrot(qi, h)                                         # scaled component local, Unreal, cm
    pos += [m[0] / 100, -m[1] / 100, m[2] / 100]            # policy local (Y negated), metres
t3d = (ROOT / 'Saved/AgentSimExport/batch2b/BodySetup_Sword_GL01.t3d').read_text(errors='replace')
hulls = []
for block in re.findall(r'VertexData=\((.*?)\),IndexData', t3d):
    pts = [[float(a) * SCALE_SWORD[0] / 100, -float(b) * SCALE_SWORD[1] / 100, float(c) * SCALE_SWORD[2] / 100]
           for a, b, c in re.findall(r'\(X=([-\d.e]+),Y=([-\d.e]+),Z=([-\d.e]+)\)', block)]
    hulls.append([[round(v, 6) for v in p] for p in pts])
assert len(hulls) == 6, len(hulls)
sword = {
    'name': 'A_Sword (Sword_GL01)', 'mass': 1.0, 'scale': SCALE_SWORD,
    'cut': {'bladeLength': 0.85000932, 'hilt': 0.15, 'halfWidth': 0.02779678, 'passThrough': False},
    'material': {'friction': 0.7, 'restitution': 0.0, 'note': 'bounceless (the sword collider\'s physical material)'},
    'linearDamping': 0.01, 'angularDamping': 0.0,
    'hulls': hulls,
    'mesh': {'positions': put('f', pos), 'vertices': len(pos) // 3, 'indices': put('I', sj['indices']), 'triangles': len(sj['indices']) // 3,
             'color': [0.85, 0.87, 0.9]},
}

# ---- spear
sp = json.loads((ROOT / 'Labs/ThrowLab/data/objects.json').read_text())['spear']
SCALE_SPEAR = [0.8623427588789339, 0.8834927125312151, 0.7619161867885869]
sc = lambda p: [round(p[k] * SCALE_SPEAR[k], 6) for k in range(3)]
spos = [c for p in sp['vertices'] for c in sc(p)]
cols = [max(0, min(255, round(c * 255))) for col in sp['colors'] for c in col]
shulls = [[sc(p) for p in h] for h in sp['hulls']]
rear = min(spos[2::3])  # the render mesh bounds, as Unreal (GetLocalBounds().Min.Z)
spear = {
    'name': 'A_Spear (SM_ImperialSpear)', 'mass': 1.2, 'scale': SCALE_SPEAR,
    'cut': {'bladeLength': 0.35783852, 'hilt': 0.5279699, 'halfWidth': 0.04686604, 'passThrough': True, 'thickness': 0.15, 'rear': rear},
    'material': {'friction': 0.6, 'restitution': 0.1, 'note': 'PhysMat_Metal (approximate values)'},
    'linearDamping': 0.01, 'angularDamping': 0.0,
    'hulls': shulls,
    'mesh': {'positions': put('f', spos), 'vertices': len(spos) // 3, 'indices': put('I', sp['triangles']), 'triangles': len(sp['triangles']) // 3,
             'colors': put('B', cols)},
}
OUT_BIN.write_bytes(bytes(blob))
OUT_JSON.write_text(json.dumps({'bin': 'weapons.bin', 'units': 'metres, weapon local: +Z toward the tip, origin at the pivot',
                                'sword': sword, 'spear': spear}, separators=(',', ':')))
tip = lambda w: max(p[2] for h in w['hulls'] for p in h)
print(OUT_JSON, OUT_BIN, len(blob), 'bytes')
for k, w in (('sword', sword), ('spear', spear)):
    c = w['cut']; print(k, 'collider tip %.4f m, cut tip (hilt + blade) %.4f m, %d hulls, %d tris' % (tip(w), c['hilt'] + c['bladeLength'], len(w['hulls']), w['mesh']['triangles']))
print('spear rear %.4f m, forward exit z %.3f cm (Unreal log: -150.817)' % (rear, (rear - spear['cut']['hilt'] - 0.15) * 100))
