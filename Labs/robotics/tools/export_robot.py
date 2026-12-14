"""Export the Prophecy robot (MimicKit physical character) for the MiniLab robotics mode.

    HANDOFF=<Prophecy>/Exports/MimicKitEquipment/Recovery_Pelvismax161960_Unreal_20261026 python3 tools/export_robot.py

Reads the frozen Get Up handoff (the one ported to Unreal/Jolt on Oct 26, Docs/RobotLocomotion.md):
  jolt/jolt-rig-generated.h   the tested Jolt rig: 15 bodies / 23 primitives, 14 joints, 34 motor axes, drag, caps
  rig/humanoid_uefn.xml       body tree and rest local rotations (joint observations remove them)
  rig/limits.json             robot body <- UEFN anchor bone, body frames vs bone frames at rest (NN pose handoff)
  policy/recovery_actor.onnx  the actor: MLP 154 -> 1024 -> 1024 -> 512 -> 34 motor velocities + 2 phase
  validation/inference_vectors.npz  32 recorded observations and the ONNX outputs (parity test)
Writes data/robot/rig.json, data/robot/getup.bin (float32 weights, layout in rig.json) and
data/robot/getup_vectors.json. Training frame: Z up, metres, quaternions x, y, z, w.
"""
import json, os, re, sys
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np

SRC = Path(os.environ.get('HANDOFF') or sys.argv[1])
OUT = Path(__file__).resolve().parents[1] / 'data/robot'
OUT.mkdir(parents=True, exist_ok=True)

# ---- the Jolt rig header (C++ initialisers)
h = (SRC / 'jolt/jolt-rig-generated.h').read_text()
num = r'[-+0-9.eE]+'
f = lambda s: [float(x) for x in re.findall(num + r'(?=f?[,)}])', s)]


def block(name):
    m = re.search(name + r'\[\]\[?\d*\]?=\{(.*?)\n\};', h, re.S)
    return [ln.strip().rstrip(',') for ln in m.group(1).strip().split('\n') if ln.strip()]


def vecs(line, tag):  # every Vec3(...) / Quat(...) in order
    return [[float(x.rstrip('f')) for x in g.split(',')] for g in re.findall(tag + r'\(([^()]*)\)', line)]


shapes = []
for ln in block('kShapes'):
    kind = int(ln[1:].split(',')[0])
    v, q = vecs(ln, 'Vec3'), vecs(ln, 'Quat')
    shapes.append({'kind': ['capsule', 'box', 'sphere'][kind], 'size': v[0], 'p': v[1], 'q': q[0]})
bodies = []
for ln in block('kBodies'):
    name = re.match(r'\{"(\w+)",(\d+),(\d+)', ln)
    v, q = vecs(ln, 'Vec3'), vecs(ln, 'Quat')
    tail = ln[ln.rfind(')') + 2:].rstrip('}').split(',')
    mass, lind, angd, maxw, maxv = [float(x.rstrip('f')) for x in tail]
    bodies.append({'name': name.group(1), 'shapes': [int(name.group(2)), int(name.group(3))], 'com': v[0], 'inertiaQ': q[0],
                   'inertia': v[1], 'mass': mass, 'linearDamping': lind, 'angularDamping': angd, 'maxAngular': maxw, 'maxLinear': maxv})
joints = []
for ln in block('kJoints'):
    head = re.match(r'\{(\d+),(\d+),', ln)
    v, q = vecs(ln, 'Vec3'), vecs(ln, 'Quat')
    ints = [[int(x) for x in g.split(',')] for g in re.findall(r'\{(-?\d+,-?\d+,-?\d+)\}', ln)]
    joints.append({'parent': int(head.group(1)), 'child': int(head.group(2)), 'parentP': v[0], 'parentQ': q[0], 'childP': v[1],
                   'childQ': q[1], 'modes': ints[0], 'limits': v[2], 'actions': ints[1], 'gains': v[3]})
pairs = [[int(a), int(b)] for a, b in re.findall(r'\{(\d+),(\d+)\}', '\n'.join(block('kDisabledPairs')))]
drag = []
for ln in block('kDrag'):
    c = float(re.match(r'\{(' + num + ')f', ln).group(1))
    first = vecs(ln, 'Vec3')[0]
    rows = vecs(ln, 'Vec4')[:3]  # Mat44 columns (Jolt is column major); symmetric here
    drag.append({'c': c, 'first': first, 'second': [r[:3] for r in rows]})
caps = [[float(x.rstrip('f')) for x in re.findall(num + 'f', h[h.find('kTorqueCaps'):])]]
caps = [caps[0][i:i + 3] for i in range(0, len(caps[0]), 3)]
assert len(shapes) == 23 and len(bodies) == 15 and len(joints) == 14 and len(drag) == 15 and len(caps) == 14, (len(shapes), len(bodies), len(joints), len(drag), len(caps))

# ---- tree, rest local rotations (MuJoCo w, x, y, z -> x, y, z, w), hinge flags
nodes = list(ET.parse(SRC / 'rig/humanoid_uefn.xml').getroot().find('worldbody').iter('body'))
names = [n.get('name') for n in nodes]
assert names == [b['name'] for b in bodies], names
local = []
for n in nodes:
    w, x, y, z = [float(v) for v in n.get('quat', '1 0 0 0').split()]
    local.append([x, y, z, w])
ball = [len(n.findall('joint')) == 3 for n in nodes]
limits = json.loads((SRC / 'rig/limits.json').read_text())
parents = [-1] + [names.index(limits['parents'][n]) for n in names[1:]]
assert all(j['parent'] == parents[j['child']] for j in joints)
anchor = {n: limits['groups'][n]['anchor'] for n in names}
groups = {n: limits['groups'][n]['colliders_from'] for n in names}  # the UEFN bones rigid within each robot body
frames = {n: {'body': limits['body_frames'][n], 'bone': limits['source_body_frames'][anchor[n]]} for n in names}

io = json.loads((SRC / 'policy/io-contract.json').read_text())
profile = json.loads((SRC / 'jolt/profile.json').read_text())
manifest = json.loads((SRC / 'manifest.json').read_text())

# ---- the actor (ONNX initialisers, in graph order)
import onnx
from onnx import numpy_helper
model = onnx.load(str(SRC / 'policy/recovery_actor.onnx'))
init = {t.name: numpy_helper.to_array(t).astype(np.float32) for t in model.graph.initializer}
order = ['obs_mean', 'obs_std', 'layers.0.weight', 'layers.0.bias', 'layers.2.weight', 'layers.2.bias', 'layers.4.weight',
         'layers.4.bias', 'motor.weight', 'motor.bias', 'phase.weight', 'phase.bias', 'action_std', 'action_mean', 'onnx::Max_53', 'onnx::Min_54']
layout, blob, at = [], [], 0
for k in order:
    a = init[k]
    layout.append({'name': k.replace('onnx::Max_53', 'action_min').replace('onnx::Min_54', 'action_max'), 'shape': list(a.shape), 'offset': at})
    blob.append(a.ravel()); at += a.size
(OUT / 'getup.bin').write_bytes(np.concatenate(blob).astype('<f4').tobytes())
ops = [n.op_type for n in model.graph.node]
assert ops == ['Sub', 'Div', 'Constant', 'Constant', 'Clip', 'Gemm', 'Relu', 'Gemm', 'Relu', 'Gemm', 'Relu', 'Gemm', 'Mul', 'Add', 'Max',
               'Min', 'Gemm', 'ReduceL2', 'Constant', 'Clip', 'Shape', 'Expand', 'Div'], ops

vec = np.load(SRC / 'validation/inference_vectors.npz')
(OUT / 'getup_vectors.json').write_text(json.dumps({k: np.round(vec[k].astype(np.float64), 9).tolist() for k in vec.files}))

rig = {
    'source': {'handoff': os.environ.get('HANDOFF_NAME', SRC.name), 'rig_sha256': re.search(r'kRigHash="(\w+)"', h).group(1), 'onnx_sha256': manifest.get('files', {}).get('policy/recovery_actor.onnx', {}).get('sha256')
               if isinstance(manifest.get('files'), dict) else None},
    'frame': 'training: Z up, metres, quaternion x, y, z, w; body positions are body origins, linear velocities COM velocities',
    'profile': profile, 'physicsHz': io['physics_hz'], 'policyHz': io['policy_hz'],
    'names': names, 'parents': parents, 'ball': ball, 'local': local, 'anchor': anchor, 'groups': groups, 'frames': frames,
    'keys': [names.index(n) for n in ['head', 'right_hand', 'left_hand', 'right_foot', 'left_foot']],
    'shapes': shapes, 'bodies': bodies, 'joints': joints, 'disabledPairs': pairs, 'drag': drag, 'torqueCaps': caps,
    'actions': io['action_map'], 'observation': io['input']['slices'],
    'policies': {'getup': {'file': 'getup.bin', 'layout': layout, 'inputs': 154, 'motors': 34, 'checkpoint': 'Recovery pelvismax 161960'}},
}
# ---- the locomotion checkpoint (optional): LOCO=<extracted locomotion_checkpoint_XXXXXXX folder> with model.pt and
# velocity_command_bounds.json. Same rig, motors and observation as Get Up (Prophecy rig.json: identical gains and
# torque caps for both controllers); obs 146 gait (-1 idle, 0 walk, 1 run), 147..148 direction (training XY, idle [1, 0]).
# Actor = the OmniPPOModel trunk + action mean + phase head, deterministic; actions clamped to the env's legal
# command bounds (command_bound_rad_s; the Unreal Clanker export used +-2 pi, see the journal).
LOCO = os.environ.get('LOCO')
if LOCO:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from ptload import load
    L = Path(LOCO); sd = load(L / 'model.pt')
    bounds = np.array(json.loads((L / 'velocity_command_bounds.json').read_text())['command_bound_rad_s'], np.float32)
    meta = json.loads((L / 'provenance.json').read_text()) if (L / 'provenance.json').exists() else {}
    it = re.search(r'(\d{7})', L.name)
    parts = {'obs_mean': sd['_obs_norm._mean'], 'obs_std': sd['_obs_norm._std'],
             'layers.0.weight': sd['_model._actor_layers.0.weight'], 'layers.0.bias': sd['_model._actor_layers.0.bias'],
             'layers.2.weight': sd['_model._actor_layers.2.weight'], 'layers.2.bias': sd['_model._actor_layers.2.bias'],
             'layers.4.weight': sd['_model._actor_layers.4.weight'], 'layers.4.bias': sd['_model._actor_layers.4.bias'],
             'motor.weight': sd['_model._action_dist._mean_net.weight'], 'motor.bias': sd['_model._action_dist._mean_net.bias'],
             'phase.weight': sd['_model._phase_out.weight'], 'phase.bias': sd['_model._phase_out.bias'],
             'action_std': sd['_a_norm._std'], 'action_mean': sd['_a_norm._mean'], 'action_min': -bounds, 'action_max': bounds}
    lay, blob, at = [], [], 0
    for k, a in parts.items():
        a = np.asarray(a, np.float32); lay.append({'name': k, 'shape': list(a.shape), 'offset': at}); blob.append(a.ravel()); at += a.size
    (OUT / 'loco.bin').write_bytes(np.concatenate(blob).astype('<f4').tobytes())
    name = 'locomotion ' + (str(int(it.group(1))) if it else L.name)
    rig['policies']['loco'] = {'file': 'loco.bin', 'layout': lay, 'inputs': 154, 'motors': 34, 'checkpoint': name,
                               'source': L.name, 'task': meta.get('task'), 'command': {'gait': 146, 'direction': [147, 148]}}
    print('loco:', name, at, 'floats')
(OUT / 'rig.json').write_text(json.dumps(rig, indent=1))
print('wrote', OUT, 'weights', at, 'floats')
