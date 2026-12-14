"""Export the game's defense models: the parry (upper-only defense, checkpoint Parry1216457 = the one the PoseAgent Blueprint
selects at tick 5: SetParryCheckpoint(Step1216457) -> Content/locomotion/NN/defense/pickers/Parry1216457) and the dodge
(checkpoint Dodge151341: SetDodgeCheckpoint(Inertia151341) -> pickers/Dodge151341) for the MiniLab's Attack tab
(js/parry.js, js/dodge.js).

    PROPHECY=<Prophecy project> python3 tools/export_defense.py

Writes data/defense/parry.bin (the 258 -> 512 -> 512 -> 90 MLP in js/mlp.js's layout) and parry.json: the saved
training skeleton (parry_skeleton.json geometry: lower / full / projection), the attacker collider catalog
(attacker_colliders.json: the six training attack boxes), the checkpoint's provenance and a parity set (inputs and
the ONNX Runtime outputs of the same file) that tests/parry.mjs checks the JS network against. data/defense/dodge.bin
+ dodge.json: the dodge's upper network (362 -> 512 -> 512 -> 112), its signed-hinge training skeleton
(dodge_skeleton.json), the six movement budgets (dodge_banks.json), the lower settings (dodge_lower_settings.json)
and a parity set. The dodge's walk / run lower networks are not exported: they are the locomotion lower the lab
already runs (data/lower.bin), identical to the last bit (checked here).
"""
import json, os
from pathlib import Path
import numpy as np
import onnx
from onnx import numpy_helper

ROOT = Path(os.environ.get('PROPHECY') or Path(__file__).resolve().parents[3])
DEF = ROOT / 'Content/locomotion/NN/defense'
CK = DEF / 'pickers/Parry1216457'
OUT = Path(__file__).resolve().parents[1] / 'data/defense'


def weights(onnx_path):
    m = onnx.load(str(onnx_path))
    return {i.name: numpy_helper.to_array(i).astype(np.float32) for i in m.graph.initializer}


def export(onnx_path, out_path):
    w = weights(onnx_path)
    t = lambda k: w[f'upper.{k}']
    parts = [t('trunk.0.weight'), t('trunk.0.bias'), t('trunk.1.weight'), t('trunk.1.bias'),
             t('trunk.3.weight'), t('trunk.3.bias'), t('trunk.4.weight'), t('trunk.4.bias'),
             t('delta_head.weight'), t('delta_head.bias')]
    blob = np.concatenate([p.ravel() for p in parts]).astype('<f4')
    out_path.write_bytes(blob.tobytes())
    return {'file': out_path.name, 'in': int(parts[0].shape[1]), 'hidden': int(parts[0].shape[0]), 'out': int(parts[8].shape[0]),
            'floats': int(blob.size), 'gates': 0}


def parity(onnx_path, n=4, width=258, seed=1216457):
    import onnxruntime as ort
    s = ort.InferenceSession(str(onnx_path), providers=['CPUExecutionProvider'])
    x = np.random.default_rng(seed).normal(0, 0.5, (n, width)).astype(np.float32)
    y = s.run(None, {'input': x})[0]
    return {'inputs': x.tolist(), 'outputs': y.tolist()}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    meta = json.loads((CK / 'parry_checkpoint.json').read_text())
    sk = json.loads((DEF / 'parry_skeleton.json').read_text())
    atk = json.loads((DEF / 'attacker_colliders.json').read_text())
    geo = {k: np.asarray(v, dtype=np.float64).reshape(-1).tolist() for k, v in sk['geometry'].items()}
    c = {
        'model': export(CK / 'prophecy_parry_upper.onnx', OUT / 'parry.bin'),
        'source': {'checkpoint': meta['file'], 'step': meta['step'], 'sha256': meta['sha256'], 'exact_forearms': meta['exact_forearms'],
                   'folder': 'Content/locomotion/NN/defense/pickers/Parry1216457'},
        'joint_names': sk['joint_names'], 'parents': sk['parents'], 'core_bones': sk['core_bones'], 'geometry': geo,
        'attacker_colliders': [{k: x[k] for k in ['name', 'bone', 'offset', 'axes', 'half']} for x in atk['colliders']],
        'parity': parity(CK / 'prophecy_parry_upper.onnx'),
    }
    (OUT / 'parry.json').write_text(json.dumps(c, separators=(',', ':')))
    print('wrote', OUT / 'parry.bin', OUT / 'parry.json')
    # the dodge
    DK = DEF / 'pickers/Dodge151341'
    dmeta = json.loads((DK / 'dodge_checkpoint.json').read_text())
    dsk = json.loads((DEF / 'dodge_skeleton.json').read_text())
    lab = np.fromfile(Path(__file__).resolve().parents[1] / 'data/lower.bin', dtype='<f4')
    for kind in ['walk', 'run']:
        w = weights(DEF / f'prophecy_dodge_{kind}.onnx')
        blob = np.concatenate([w[f'frozen.models.{kind}.net.{k}'].ravel() for k in
                               ['0.weight', '0.bias', '1.weight', '1.bias', '3.weight', '3.bias', '4.weight', '4.bias', '6.weight', '6.bias']])
        assert blob.size == lab.size and np.array_equal(blob, lab), f'dodge {kind} lower differs from data/lower.bin'
    settings = json.loads((DEF / 'dodge_lower_settings.json').read_text())
    assert settings['walk'] == settings['run']
    d = {
        'model': export(DK / 'prophecy_dodge_upper.onnx', OUT / 'dodge.bin'),
        'source': {'checkpoint': dmeta['file'], 'step': dmeta['step'], 'sha256': dmeta['sha256'], 'exact_forearms': dmeta['exact_forearms'],
                   'folder': 'Content/locomotion/NN/defense/pickers/Dodge151341', 'lower': 'walk / run = data/lower.bin'},
        'joint_names': dsk['joint_names'], 'parents': dsk['parents'],
        'geometry': {k: np.asarray(v, dtype=np.float64).reshape(-1).tolist() for k, v in dsk['geometry'].items()},
        'limits': json.loads((DEF / 'dodge_banks.json').read_text())['limits'],
        'lower_settings': settings['run'],
        'parity': parity(DK / 'prophecy_dodge_upper.onnx', width=362, seed=151341),
    }
    (OUT / 'dodge.json').write_text(json.dumps(d, separators=(',', ':')))
    print('wrote', OUT / 'dodge.bin', OUT / 'dodge.json')


if __name__ == '__main__':
    main()
