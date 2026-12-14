"""Export the game's attack model (Slash2 v3, checkpoint PredictivePin184064 = Content/locomotion/NN/Attack184064,
the one the PoseAgent Blueprint selects at tick 5: SetAttackCheckpoint) for the MiniLab's Attack tab.

    PROPHECY=<Prophecy project> python3 tools/export_attack.py

The game's native path (ProphecySlashNative.inl, SlashFastGeometry::Use): two float32 MLPs (lower 51 -> 43, upper
217 -> 90 deltas + 2 sigmoid gates, prophecy_slash_upper_neural.onnx) and native geometry (cone, pins, limb IK,
hand clamp) instead of the cone ONNX. Writes data/attack/lower.bin, upper.bin (layout of js/mlp.js; the upper's
delta and gate heads stacked into one 92-row head, the gates' sigmoid applied in js/slash.js) and attack.json (the
runtime + native contract fields js/slash.js reads, the AttackTargetReach limits).
"""
import json, os, re
from pathlib import Path
import numpy as np
import onnx
from onnx import numpy_helper

ROOT = Path(os.environ.get('PROPHECY') or Path(__file__).resolve().parents[3])
NN = ROOT / 'Content/locomotion/NN'
CK = NN / 'Attack184064'
OUT = Path(__file__).resolve().parents[1] / 'data/attack'


def export(onnx_path, out_path, gate=False):
    m = onnx.load(str(onnx_path))
    w = {i.name: numpy_helper.to_array(i).astype(np.float32) for i in m.graph.initializer}
    pre = 'network' if any(k.startswith('network.') for k in w) else 'source'
    t = lambda k: w[f'{pre}.{k}']
    head_w, head_b = t('delta_head.weight'), t('delta_head.bias')
    if gate:
        head_w = np.concatenate([head_w, t('gate_head.weight')]); head_b = np.concatenate([head_b, t('gate_head.bias')])
    parts = [t('trunk.0.weight'), t('trunk.0.bias'), t('trunk.1.weight'), t('trunk.1.bias'),
             t('trunk.3.weight'), t('trunk.3.bias'), t('trunk.4.weight'), t('trunk.4.bias'), head_w, head_b]
    blob = np.concatenate([p.ravel() for p in parts]).astype('<f4')
    out_path.write_bytes(blob.tobytes())
    return {'file': out_path.name, 'in': int(parts[0].shape[1]), 'hidden': int(parts[0].shape[0]), 'out': int(head_w.shape[0]),
            'floats': int(blob.size), 'gates': 2 if gate else 0}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    R = json.loads((CK / 'prophecy_slash_runtime.json').read_text())
    N = json.loads((CK / 'prophecy_slash_native.json').read_text())
    F = json.loads((CK / 'prophecy_slash_fast.json').read_text())
    assert R['checkpoint_sha256'] == N['checkpoint_sha256'] == F['checkpoint_sha256']
    assert R['transition_schema'] == N['transition_schema'] == 'slash2_no_frozen_clamped_v1'
    assert N['networks']['lower']['input_dim'] == 51 and N['networks']['upper']['input_dim'] == 217
    c = {
        'lower_model': export(CK / N['networks']['lower']['file'], OUT / 'lower.bin'),
        'upper_model': export(CK / F['upper_file'], OUT / 'upper.bin', gate=True),
        'source': {'checkpoint': R['checkpoint_path'], 'step': R['checkpoint_step'], 'sha256': R['checkpoint_sha256'],
                   'folder': 'Content/locomotion/NN/Attack184064'},
    }
    for k in ['input_dim', 'output_dim', 'bone_names', 'parents', 'root_position_m', 'root_rotation', 'seed_input',
              'startup_expected', 'attack_labels', 'post_hit_tail_steps', 'gate_threshold']:
        c[k] = R[k]
    for k in ['core_bones', 'pose_delta_scale', 'foot_half_dims', 'toe_half_dims', 'sole_offset', 'ground',
              'lower_geometry', 'full_geometry', 'lower_limbs', 'full_limbs', 'pin_full_strength_at', 'calf_foot_margin_m']:
        c[k] = N[k]
    reach = ROOT / 'Docs/AttackTargetReach.json'
    if reach.exists(): c['target_reach'] = json.loads(reach.read_text())
    (OUT / 'attack.json').write_text(json.dumps(c, separators=(',', ':')))
    print({k: c[k] for k in ['lower_model', 'upper_model']})


if __name__ == '__main__':
    main()
