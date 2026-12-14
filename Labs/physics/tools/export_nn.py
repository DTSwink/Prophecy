"""Export the game's run locomotion checkpoints for the MiniLab (plain JS inference, no ONNX runtime).

    PROPHECY=<Prophecy project> python3 tools/export_nn.py

Writes data/lower.bin, data/upper.bin (float32 little-endian: W0 b0 g1 be1 W3 b3 g4 be4 W6 b6, rows = outputs)
and data/contract.json (only the fields the runtime reads, from the same files the game loads).
"""
import json, os, re
from pathlib import Path
import numpy as np
import onnx
from onnx import numpy_helper

ROOT = Path(os.environ.get('PROPHECY') or Path(__file__).resolve().parents[3])  # the Prophecy project (sources)
NN = ROOT / 'Content/locomotion/NN'
SRC = ROOT / 'Source/GameAnimationSample3/Private'
OUT = Path(__file__).resolve().parents[1] / 'data'


def export(onnx_path, out_path):
    m = onnx.load(str(onnx_path))
    w = {i.name: numpy_helper.to_array(i).astype(np.float32) for i in m.graph.initializer}
    names = sorted(w, key=lambda k: (int(re.search(r'\.(\d+)\.', k).group(1)) if re.search(r'\.(\d+)\.', k) else 99, k.endswith('bias')))
    # order: Gemm0 (W,b), LN1 (g,b), Gemm3 (W,b), LN4 (g,b), head (W,b)
    gemm = [k for k in w if w[k].ndim == 2]
    gemm.sort(key=lambda k: (int(re.search(r'\.(\d+)\.', k).group(1)) if re.search(r'\.(\d+)\.', k) else 99))
    ln = [k[:-len('weight')] for k in w if w[k].ndim == 1 and k.endswith('weight')]
    ln.sort(key=lambda k: int(re.search(r'\.(\d+)\.', k).group(1)))
    order = []
    for g, l in zip(gemm[:2], ln):
        order += [g, g[:-len('weight')] + 'bias', l + 'weight', l + 'bias']
    order += [gemm[2], gemm[2][:-len('weight')] + 'bias']
    blob = np.concatenate([w[k].ravel() for k in order]).astype('<f4')
    out_path.write_bytes(blob.tobytes())
    shape = [int(w[gemm[0]].shape[1]), int(w[gemm[0]].shape[0]), int(w[gemm[2]].shape[0])]
    return {'file': out_path.name, 'in': shape[0], 'hidden': shape[1], 'out': shape[2], 'floats': int(blob.size)}


def floats_in(header):
    body = header.read_text()
    body = body[body.index('{', body.index('PelvisLocal')) + 1: body.index('};')]
    return [float(v.rstrip('f')) for v in re.findall(r'-?[\d.]+(?:e-?\d+)?f', body)]


def forearm_idle():
    text = (SRC / 'ProphecyFKReturnData.h').read_text()
    q = {}
    for side in 'lr':
        m = re.search(r'TEXT\("lowerarm_%s"\),\s*TEXT\("upperarm_%s"\),\s*\d+,\s*\{([^}]*)\}' % (side, side), text)
        q[side] = [float(v.rstrip('f')) for v in m.group(1).split(',')]
    return [q['l'], q['r']]


def main():
    OUT.mkdir(exist_ok=True)
    L = json.loads((NN / 'prophecy_lower_body_runtime.json').read_text())
    U = json.loads((NN / 'Upper82500/prophecy_upper_body_runtime.json').read_text())
    rig = json.loads((ROOT / 'AgentSim/data/native-rig.json').read_text())
    c = {
        'lower_model': export(NN / 'prophecy_lower_body_run_b100.onnx', OUT / 'lower.bin'),
        'upper_model': export(NN / 'Upper82500/prophecy_upper_body_b100.onnx', OUT / 'upper.bin'),
        'source': {'lower': L['checkpoint_path'], 'lower_sha256': L['checkpoint_sha256'],
                   'upper': U['checkpoint_path'], 'upper_step': U.get('checkpoint_step')},
    }
    for k in ['max_speed_scale_final', 'max_turn_rate_scale_final', 'pose_delta_scale_final', 'body_names', 'parents_body',
              'local_offsets_m', 'ik_limb_specs', 'ik_limb_lengths_m', 'ik_local_pole_axes', 'ik_toe_offsets_m', 'ik_toe_axes',
              'ik_toe_alpha_rad', 'foot_roll', 'seed_phase_states', 'seed_root_rotation_rows']:
        c[k] = L[k]
    assert U['body_names'] == L['body_names'] and U['parents_body'] == L['parents_body']
    c['upper_local_offsets_m'] = U['local_offsets_m']
    for k in ['core_bones', 'arm_specs', 'arm_limb_lengths_m', 'arm_local_pole_axes']:
        c[k] = U[k]
    c['upper_idle_seed'] = floats_in(SRC / 'ProphecyUpperIdleSeed.h')
    assert len(c['upper_idle_seed']) == 90
    c['forearm_idle_ue'] = forearm_idle()
    # Display only: the physics asset's collision shapes, bone-local in Unreal centimetres.
    c['body_shapes'] = {b['name']: [{k: s[k] for k in ['kind', 'radius_cm', 'cylinder_length_cm', 'half_extent_cm']} |
                                    {'pos': s['local']['position_cm'], 'quat': s['local']['rotation_xyzw']} for s in b['shapes']]
                        for b in rig['bodies']}
    (OUT / 'contract.json').write_text(json.dumps(c, separators=(',', ':')))
    print({k: c[k] for k in ['lower_model', 'upper_model']})


if __name__ == '__main__':
    main()
