"""Convert animation sources to MetaHuman RAW controls (what rl.evaluate takes).

- MetaHuman Animator (UE audio-driven): per-frame GUI control values ("CTRL_L_brow_down.ty" ...) or raw
  "CTRL_expressions_*" curves from an exported anim sequence.
- Audio2Face-3D: ARKit-style blendshape weights -> GUI controls (hand mapping, documented below) -> raw.
GUI -> raw uses the DNA's own piecewise-linear table (Ada.dna), like RigLogic.
"""
import numpy as np
G = np.load('/home/claude/face/ada_gui2raw.npz')
GUI = list(G['gui_names']); GIX = {n: i for i, n in enumerate(GUI)}
RAW = list(np.load('/home/claude/face/ada_head_lod0.npz')['raw_names'])

def gui_to_raw(gui):
    """gui: dict name->value (names with or without .tx/.ty; bare name means .ty) -> dict raw name->value"""
    g = np.zeros(len(GUI))
    for k, v in gui.items():
        k2 = k if k in GIX else (k + '.ty' if k + '.ty' in GIX else None)
        if k2 is not None: g[GIX[k2]] = v
    raw = np.zeros(len(RAW))
    for i, o, a, b, s, c in zip(G['inp'], G['out'], G['fr'], G['to'], G['sl'], G['cu']):
        x = g[i]; lo, hi = min(a, b), max(a, b)
        if lo <= x <= hi: raw[o] += s * x + c
    return {RAW[i]: float(v) for i, v in enumerate(raw) if abs(v) > 1e-5}

def mha_frame(d):
    """one MetaHuman Animator frame (GUI or raw-curve names) -> raw dict"""
    raw_direct = {k.replace('CTRL_expressions_', 'CTRL_expressions.'): v for k, v in d.items() if k.startswith('CTRL_expressions')}
    if raw_direct: return raw_direct
    return gui_to_raw(d)

LR = lambda a, gl, gr: [(a + 'Left', gl), (a + 'Right', gr)]
# ARKit name -> list of (GUI control, gain). Signs follow the MetaHuman face board (+ty up/raise unless noted).
ARKIT = dict([
    ('jawOpen', [('CTRL_C_jaw.ty', 1.0)]), ('jawForward', [('CTRL_C_jaw_fwdBack.ty', -1.0)]),
    ('jawLeft', [('CTRL_C_jaw.tx', 1.0)]), ('jawRight', [('CTRL_C_jaw.tx', -1.0)]),
    ('mouthClose', [('CTRL_L_mouth_lipsTogetherU.ty', 1.0), ('CTRL_R_mouth_lipsTogetherU.ty', 1.0),
                    ('CTRL_L_mouth_lipsTogetherD.ty', 1.0), ('CTRL_R_mouth_lipsTogetherD.ty', 1.0)]),
    ('mouthFunnel', [(f'CTRL_{s}_mouth_funnel{u}.ty', 1.0) for s in 'LR' for u in 'UD']),
    ('mouthPucker', [(f'CTRL_{s}_mouth_purse{u}.ty', 1.0) for s in 'LR' for u in 'UD']),
    ('mouthLeft', [('CTRL_C_mouth.tx', 1.0)]), ('mouthRight', [('CTRL_C_mouth.tx', -1.0)]),
    ('mouthRollUpper', [('CTRL_L_mouth_lipsRollU.ty', 1.0), ('CTRL_R_mouth_lipsRollU.ty', 1.0)]),
    ('mouthRollLower', [('CTRL_L_mouth_lipsRollD.ty', 1.0), ('CTRL_R_mouth_lipsRollD.ty', 1.0)]),
    ('mouthShrugUpper', [('CTRL_L_jaw_ChinRaiseU.ty', 1.0), ('CTRL_R_jaw_ChinRaiseU.ty', 1.0)]),
    ('mouthShrugLower', [('CTRL_L_jaw_ChinRaiseD.ty', 1.0), ('CTRL_R_jaw_ChinRaiseD.ty', 1.0)]),
    ('cheekPuff', [('CTRL_L_mouth_suckBlow.ty', 1.0), ('CTRL_R_mouth_suckBlow.ty', 1.0)]),
    ('browInnerUp', [('CTRL_L_brow_raiseIn.ty', 1.0), ('CTRL_R_brow_raiseIn.ty', 1.0)]),
    ('tongueOut', [('CTRL_C_tongue_inOut.ty', 1.0)]),
])
for side, s in (('Left', 'L'), ('Right', 'R')):
    ARKIT.update({
        'mouthSmile' + side: [(f'CTRL_{s}_mouth_cornerPull.ty', 1.0)],
        'mouthFrown' + side: [(f'CTRL_{s}_mouth_cornerDepress.ty', 1.0)],
        'mouthDimple' + side: [(f'CTRL_{s}_mouth_dimple.ty', 1.0)],
        'mouthStretch' + side: [(f'CTRL_{s}_mouth_stretch.ty', 1.0)],
        'mouthPress' + side: [(f'CTRL_{s}_mouth_pressU.ty', 1.0), (f'CTRL_{s}_mouth_pressD.ty', 1.0)],
        'mouthLowerDown' + side: [(f'CTRL_{s}_mouth_lowerLipDepress.ty', 1.0)],
        'mouthUpperUp' + side: [(f'CTRL_{s}_mouth_upperLipRaise.ty', 1.0)],
        'browDown' + side: [(f'CTRL_{s}_brow_down.ty', 1.0)],
        'browOuterUp' + side: [(f'CTRL_{s}_brow_raiseOut.ty', 1.0)],
        'cheekSquint' + side: [(f'CTRL_{s}_eye_cheekRaise.ty', 1.0)],
        'noseSneer' + side: [(f'CTRL_{s}_nose.ty', 1.0)],
        'eyeBlink' + side: [(f'CTRL_{s}_eye_blink.ty', 1.0)],
        'eyeSquint' + side: [(f'CTRL_{s}_eye_squintInner.ty', 1.0)],
        'eyeWide' + side: [(f'CTRL_{s}_eye_blink.ty', -1.0)],
        'eyeLookUp' + side: [(f'CTRL_{s}_eye.ty', 1.0)], 'eyeLookDown' + side: [(f'CTRL_{s}_eye.ty', -1.0)],
        'eyeLookIn' + side: [(f'CTRL_{s}_eye.tx', 1.0 if s == 'L' else -1.0)],
        'eyeLookOut' + side: [(f'CTRL_{s}_eye.tx', -1.0 if s == 'L' else 1.0)],
    })

def arkit_frame(w):
    """w: dict ARKit-style name -> weight (case-insensitive, 'Left'/'_L' tolerated) -> raw dict"""
    norm = {k.lower().replace('_l', 'left').replace('_r', 'right'): k for k in ARKIT}
    gui = {}
    for k, v in w.items():
        key = norm.get(k.lower().replace('_l', 'left').replace('_r', 'right'))
        if key is None: continue
        for ctrl, gain in ARKIT[key]: gui[ctrl] = gui.get(ctrl, 0.0) + gain * float(v)
    return gui_to_raw(gui)
