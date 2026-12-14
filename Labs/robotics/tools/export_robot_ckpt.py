"""Add one more robot checkpoint to data/robot/rig.json for the lab's checkpoint pickers (Options > Lab > Robot checkpoints).

    python3 tools/export_robot_ckpt.py <extracted checkpoint folder> loco|getup [label]

The folder is an extracted MimicKit checkpoint zip (model.pt, velocity_command_bounds.json, engine_config.yaml). The
rig, motors, torque caps and observation must be the handoff's (154 inputs, 34 motors; the script checks the shapes).
Written like tools/export_robot60.py: the actor trunk + action mean + phase head, deterministic; actions clamped to
the checkpoint's command bounds. Writes data/robot/<role>_<iteration>.bin and rig.policies[<role>_<iteration>] =
{..., role, physicsHz, lazy: true}: lazy checkpoints are fetched only when picked (js/robot.js ensurePolicy).
"""
import json, re, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ptload import load

OUT = Path(__file__).resolve().parents[1] / 'data/robot'
L, role = Path(sys.argv[1]), sys.argv[2]
label = sys.argv[3] if len(sys.argv) > 3 else None
assert role in ('loco', 'getup'), role
rig = json.loads((OUT / 'rig.json').read_text())
sd = load(L / 'model.pt')
eng = (L / 'engine_config.yaml').read_text()
hz = int(re.search(r'sim_freq:\s*(\d+)', eng).group(1)); pol = int(re.search(r'control_freq:\s*(\d+)', eng).group(1))
assert pol == 30 and hz in (60, 240), (hz, pol)
bounds = np.array(json.loads((L / 'velocity_command_bounds.json').read_text())['command_bound_rad_s'], np.float32)
meta = json.loads((L / 'provenance.json').read_text()) if (L / 'provenance.json').exists() else {}
parts = {'obs_mean': sd['_obs_norm._mean'], 'obs_std': sd['_obs_norm._std'],
         'layers.0.weight': sd['_model._actor_layers.0.weight'], 'layers.0.bias': sd['_model._actor_layers.0.bias'],
         'layers.2.weight': sd['_model._actor_layers.2.weight'], 'layers.2.bias': sd['_model._actor_layers.2.bias'],
         'layers.4.weight': sd['_model._actor_layers.4.weight'], 'layers.4.bias': sd['_model._actor_layers.4.bias'],
         'motor.weight': sd['_model._action_dist._mean_net.weight'], 'motor.bias': sd['_model._action_dist._mean_net.bias'],
         'phase.weight': sd['_model._phase_out.weight'], 'phase.bias': sd['_model._phase_out.bias'],
         'action_std': sd['_a_norm._std'], 'action_mean': sd['_a_norm._mean'], 'action_min': -bounds, 'action_max': bounds}
assert tuple(np.asarray(parts['layers.0.weight']).shape) == (1024, 154) and tuple(np.asarray(parts['motor.weight']).shape) == (34, 512)
lay, blob, at = [], [], 0
for k, a in parts.items():
    a = np.asarray(a, np.float32); lay.append({'name': k, 'shape': list(a.shape), 'offset': at}); blob.append(a.ravel()); at += a.size
it = int(re.search(r'(\d{7})', L.name).group(1))
key = f'{role}_{it}'
(OUT / f'{key}.bin').write_bytes(np.concatenate(blob).astype('<f4').tobytes())
spec = {'file': f'{key}.bin', 'layout': lay, 'inputs': 154, 'motors': 34,
        'checkpoint': f"{'locomotion' if role == 'loco' else 'Get Up'} {'' if hz == 240 else '60 Hz '}{it}", 'label': label,
        'source': L.name, 'task': meta.get('task'), 'run': meta.get('run') or meta.get('run_name'),
        'role': role, 'physicsHz': hz, 'policyHz': pol, 'lazy': True}
if role == 'loco': spec['command'] = {'gait': 146, 'direction': [147, 148]}
rig['policies'][key] = spec
(OUT / 'rig.json').write_text(json.dumps(rig, indent=1))
print(key, spec['checkpoint'], hz, 'Hz', at, 'floats')
