"""Add the 60 Hz robot checkpoints to data/robot/rig.json (lab/robotics, Options > Robot physics 60 / 240 Hz).

    python3 tools/export_robot60.py <loco checkpoint folder> <get-up checkpoint folder>

Each folder is an extracted MimicKit checkpoint zip (model.pt, velocity_command_bounds.json, engine_config.yaml), from
the shared 60 Hz trainings (Prophecy TrainingJournal "shared60": native 60 Hz physics, 30 Hz policy, the same rig,
motors, torque caps and observation as the 240 Hz handoff). Written like tools/export_robot.py's loco: the actor
trunk + action mean + phase head, deterministic; actions clamped to the checkpoint's command bounds. Writes
loco60.bin / getup60.bin and rig.policies.loco60 / getup60 ({..., physicsHz: 60}); the 240 Hz policies stay.
"""
import json, re, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ptload import load

OUT = Path(__file__).resolve().parents[1] / 'data/robot'
rig = json.loads((OUT / 'rig.json').read_text())


def export(folder, key):
    L = Path(folder); sd = load(L / 'model.pt')
    eng = (L / 'engine_config.yaml').read_text()
    hz = int(re.search(r'sim_freq:\s*(\d+)', eng).group(1)); pol = int(re.search(r'control_freq:\s*(\d+)', eng).group(1))
    assert (hz, pol) == (60, 30), (hz, pol)
    bounds = np.array(json.loads((L / 'velocity_command_bounds.json').read_text())['command_bound_rad_s'], np.float32)
    meta = json.loads((L / 'provenance.json').read_text()) if (L / 'provenance.json').exists() else {}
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
    (OUT / f'{key}.bin').write_bytes(np.concatenate(blob).astype('<f4').tobytes())
    it = re.search(r'(\d{7})', L.name)
    spec = {'file': f'{key}.bin', 'layout': lay, 'inputs': 154, 'motors': 34, 'checkpoint': f"{'locomotion' if key == 'loco60' else 'Get Up'} 60 Hz {int(it.group(1)) if it else L.name}",
            'source': L.name, 'run': meta.get('run') or meta.get('run_name'), 'physicsHz': hz, 'policyHz': pol}
    if key == 'loco60': spec['command'] = {'gait': 146, 'direction': [147, 148]}
    rig['policies'][key] = spec
    print(key, spec['checkpoint'], at, 'floats')


export(sys.argv[1], 'loco60')
export(sys.argv[2], 'getup60')
(OUT / 'rig.json').write_text(json.dumps(rig, indent=1))
