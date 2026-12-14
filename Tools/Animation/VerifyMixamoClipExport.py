"""Compare a UEFN animation-only export with the known-good Cascadeur file.

Usage (Stepper Python 3.10 with Autodesk FBX SDK):
  python -I Tools/Animation/VerifyMixamoClipExport.py "<export.fbx>"
"""
import sys
import fbx
sys.path.insert(0, 'C:/Users/singerie/Documents/Cursor/stepper/fbx_npz_pipeline')
from fbx_to_npz import load_scene, collect_skeleton_nodes

REFERENCE = 'C:/Users/singerie/Documents/cascadeur/Sitting_Idle_Anim1.FBX'
names = {}
for f in [sys.argv[1], REFERENCE]:
    m, s = load_scene(f)
    nodes = collect_skeleton_nodes(s)
    meshes = sum(1 for i in range(s.GetNodeCount()) if s.GetNode(i).GetMesh())
    span = s.GetCurrentAnimationStack().GetLocalTimeSpan()
    fps = fbx.FbxTime.GetFrameRate(s.GetGlobalSettings().GetTimeMode())
    d = span.GetDuration().GetSecondDouble()
    print(f.split('/')[-1], 'bones', len(nodes), 'meshes', meshes, 'poses', s.GetPoseCount(),
          'fps', fps, 'sec', round(d, 3), 'frames', round(d * fps) + 1)
    if f != REFERENCE:
        for bone in ['pelvis', 'head', 'foot_l', 'hand_r']:
            n = next(x for x in nodes if x.GetName() == bone)
            row = []
            for k in range(5):
                t = fbx.FbxTime()
                t.SetSecondDouble(d * k / 4)
                v = n.EvaluateGlobalTransform(t).GetT()
                row.append([round(v[i], 1) for i in range(3)])
            print('  ', bone, row)
    names[f] = [x.GetName() for x in nodes]
    m.Destroy()
print('same bone names/order as reference:', names[sys.argv[1]] == names[REFERENCE])
