"""Export the game's physics asset for the MiniLab sim mode: PA_UEFN_Mannequin as captured by AgentSim
(AgentSim/data/native-rig.json: bodies, masses, shapes, joint frames and limits) and its disabled collision pairs
(AgentSim/data/phat-disabled-pairs.txt).

    PROPHECY=<Prophecy project> python3 tools/export_physics.py

Writes data/physics.json in MiniLab's bone frame (the contract's policy-local frame: Unreal local with Y negated,
metres; a rotation q = (x, y, z, w) becomes (-x, y, -z, w)). Capsules keep Unreal's local Z axis.
"""
import json, os
from pathlib import Path

ROOT = Path(os.environ.get('PROPHECY') or Path(__file__).resolve().parents[3])  # the Prophecy project (sources)
RIG = ROOT / 'AgentSim/data/native-rig.json'
PAIRS = ROOT / 'AgentSim/data/phat-disabled-pairs.txt'
CONTRACT = Path(__file__).resolve().parents[1] / 'data/contract.json'
OUT = Path(__file__).resolve().parents[1] / 'data/physics.json'

rig = json.loads(RIG.read_text())
names = json.loads(CONTRACT.read_text())['body_names']
pos = lambda p: [round(p[0] / 100, 6), round(-p[1] / 100, 6), round(p[2] / 100, 6)]
rot = lambda q: [round(-q[0], 9), round(q[1], 9), round(-q[2], 9), round(q[3], 9)]
frame = lambda f: {'p': pos(f['position_cm']), 'q': rot(f['rotation_xyzw'])}
bodies = []
for b in rig['bodies']:
    shapes = []
    for s in b['shapes']:
        out = {'kind': s['kind'], **frame(s['local'])}
        if s['kind'] == 'capsule': out.update(radius=s['radius_cm'] / 100, halfLength=s['cylinder_length_cm'] / 200)
        elif s['kind'] == 'box': out.update(half=[x / 100 for x in s['half_extent_cm']])
        elif s['kind'] == 'sphere': out.update(radius=s['radius_cm'] / 100)
        else: raise SystemExit('unsupported shape ' + s['kind'])
        shapes.append(out)
    bodies.append({'name': b['name'], 'bone': names.index(b['name']), 'mass': b['mass_kg'], 'shapes': shapes})
joints = [{'child': j['child'], 'parent': j['parent'], 'childFrame': frame(j['child_frame']), 'parentFrame': frame(j['parent_frame']),
           'modes': j['angular_modes_twist_swing2_swing1'], 'limitsDeg': j['angular_limits_deg_twist_swing2_swing1'], 'linear': j['linear_modes']}
          for j in rig['joints']]
index = {b['name']: i for i, b in enumerate(bodies)}
pairs = [sorted([index[a], index[b]]) for a, b in (l.split() for l in PAIRS.read_text().splitlines() if l.strip())]
OUT.write_text(json.dumps({'source': rig['physics_asset'], 'note': 'angular modes: 0 free, 1 limited, 2 locked (UE EAngularConstraintMotion); order twist, swing2, swing1',
                           'bodies': bodies, 'joints': joints, 'disabledPairs': pairs}, separators=(',', ':')))
print(OUT, len(bodies), 'bodies', len(joints), 'joints', len(pairs), 'disabled pairs')
