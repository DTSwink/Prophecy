"""Export the skinned characters for the MiniLab display: the UEFN mannequin (AgentSim/data/export/SKM_UEFN_Mannequin.fbx)
and the Boss keeper (SKM_Boss_UEFN_Fitted.fbx, Saved/BossUEFNCompatible/20260908_Stitched on the user's computer).

    PROPHECY=<Prophecy project> python3 tools/export_skins.py [boss.fbx]

Writes data/skin_<name>.json + .bin: bind-pose vertices (metres, FBX global), triangles grouped by material, the 4
strongest skin influences per vertex, and every bone's bind frame. Unreal's FBX export negates Y, which is exactly
MiniLab's bone frame convention (the contract's policy-local frame), so a vertex in a bone's FBX bind frame is that
bone's MiniLab local position (checked below against the NN rig's offsets for the mannequin).
Textures are not exported (the Boss's are only in its .uasset): materials get flat colours.
"""
import json, os, struct, sys
from pathlib import Path
from fbx_binary import parse, find

ROOT = Path(os.environ.get('PROPHECY') or Path(__file__).resolve().parents[3])  # the Prophecy project (sources)
OUT = Path(__file__).resolve().parents[1] / 'data'
CONTRACT = json.loads((OUT / 'contract.json').read_text())
NN = CONTRACT['body_names']
COLORS = {  # flat colours per material slot (substring match)
    'M_UEFN_Mannequin': 0xb7bcc4, 'body': 0xc9a48a, 'head': 0xc9a48a, 'teeth': 0xe8e4da, 'eyeLeft': 0xf1efe9, 'eyeRight': 0xf1efe9,
    'eyeshell': 0xffffff, 'eyeEdge': 0xc9a48a, 'eyelashes': 0x2a211c,
}

def name(n): return n.split(b'\x00')[0].decode()

def export(fbx, key, reference=None):
    top = parse(fbx)
    objs = {}
    for section in ('Geometry', 'Model', 'Deformer', 'Material'):
        for n in find(top, section): objs[n[1][0]] = n
    conns = [(c[1][1], c[1][2]) for c in next(find(top, 'Connections'))[2] if c[1][0] == b'OO']
    parent_of = {}
    for child, par in conns: parent_of.setdefault(child, []).append(par)
    geo = next(n for n in objs.values() if n[0] == 'Geometry')
    verts = next(find(geo[2], 'Vertices'))[1][0]
    poly = next(find(geo[2], 'PolygonVertexIndex'))[1][0]
    lm = list(find(geo[2], 'LayerElementMaterial'))
    mat_ids = next(find(lm[0][2], 'Materials'))[1][0] if lm else [0]
    mapping = next(find(lm[0][2], 'MappingInformationType'))[1][0] if lm else b'AllSame'
    # materials connected to the mesh model, in connection order (the index space of LayerElementMaterial)
    mesh_model = next(p for p in parent_of.get(geo[1][0], []) if p in objs and objs[p][0] == 'Model')
    materials = [name(objs[c][1][1]) for c, p in conns if p == mesh_model and c in objs and objs[c][0] == 'Material']
    # bones and their parents
    bones = {i: n for i, n in objs.items() if n[0] == 'Model' and n[1][2] in (b'LimbNode', b'Root', b'Null') and i != mesh_model}
    bone_parent = {i: next((p for p in parent_of.get(i, []) if p in bones), None) for i in bones}
    # clusters: bone -> (indexes, weights, transform, transform link)
    clusters = {}
    for i, n in objs.items():
        if n[0] != 'Deformer' or b'Cluster' not in n[1][2]: continue
        bone = next(c for c, p in conns if p == i and c in bones)
        g = lambda k: next((x[1][0] for x in n[2] if x[0] == k), [])
        clusters[bone] = (g('Indexes'), g('Weights'), g('Transform'), g('TransformLink'))
    order, seen = [], set()
    def visit(i):
        if i in seen: return
        if bone_parent[i] is not None: visit(bone_parent[i])
        seen.add(i); order.append(i)
    for i in bones: visit(i)
    index = {b: k for k, b in enumerate(order)}
    mesh_global = next(iter(clusters.values()))[2]
    def mat(m): return [[m[0], m[1], m[2]], [m[4], m[5], m[6]], [m[8], m[9], m[10]]], [m[12], m[13], m[14]]  # rows = local axes (column-major FBX)
    def apply(m, v): R, t = mat(m); return [v[0] * R[0][k] + v[1] * R[1][k] + v[2] * R[2][k] + t[k] for k in range(3)]
    # bind frames (metres); bones without a cluster inherit their parent's frame via their Lcl transform is not needed:
    # every UEFN bone here has a cluster (zero-weight ones included); fall back to the parent's frame otherwise
    bind = []
    for b in order:
        if b in clusters and clusters[b][3]:
            R, t = mat(clusters[b][3]); bind.append({'R': [x for r in R for x in r], 't': [x / 100 for x in t]})
        else: bind.append(bind[index[bone_parent[b]]] if bone_parent[b] is not None else {'R': [1, 0, 0, 0, 1, 0, 0, 0, 1], 't': [0, 0, 0]})
    names = [name(bones[b][1][1]) for b in order]
    # vertices in the bind (global) frame
    n_v = len(verts) // 3
    pos = [apply(mesh_global, verts[3 * i:3 * i + 3]) for i in range(n_v)]
    infl = [[] for _ in range(n_v)]
    for b, (idx, w, _, _) in clusters.items():
        for i, x in zip(idx, w):
            if x > 0: infl[i].append((x, index[b]))
    skin_i, skin_w, unweighted = [], [], 0
    for lst in infl:
        lst = sorted(lst, reverse=True)[:4]
        if not lst: unweighted += 1; lst = [(1.0, index[next(b for b in order if name(bones[b][1][1]) == 'pelvis')])]
        s = sum(x for x, _ in lst)
        lst = [(x / s, k) for x, k in lst] + [(0.0, 0)] * (4 - len(lst))
        skin_i += [k for _, k in lst]; skin_w += [x for x, _ in lst]
    # triangles by material
    tris = {}
    face, pi = [], 0
    for k in poly:
        if k < 0:
            face.append(~k); m = mat_ids[pi] if mapping == b'ByPolygon' else mat_ids[0]
            tris.setdefault(m, []).extend(x for j in range(1, len(face) - 1) for x in (face[0], face[j], face[j + 1]))
            face = []; pi += 1
        else: face.append(k)
    groups, indices = [], []
    for m in sorted(tris):
        groups.append({'start': len(indices), 'count': len(tris[m]), 'material': m}); indices += tris[m]
    mats = [{'name': n, 'color': next((c for k, c in COLORS.items() if k in n), 0xc0c0c0)} for n in materials]
    # check the frame convention against the NN rig (bind offset of each NN bone in its parent's frame)
    def local(c, p):
        Rp, tp = bind[p]['R'], bind[p]['t']; d = [bind[c]['t'][k] - tp[k] for k in range(3)]
        return [sum(d[k] * Rp[3 * r + k] for k in range(3)) for r in range(3)]
    check = {}
    for k, n in enumerate(names):
        if n in NN and NN.index(n) > 0:
            pn = NN[CONTRACT['parents_body'][NN.index(n)]]
            if pn in names:
                ref = (CONTRACT['upper_local_offsets_m'] if n not in ('thigh_l', 'calf_l', 'foot_l', 'ball_l', 'thigh_r', 'calf_r', 'foot_r', 'ball_r') else CONTRACT['local_offsets_m'])[NN.index(n)]
                got = local(k, names.index(pn)); check[n] = round(max(abs(got[j] - ref[j]) for j in range(3)) * 100, 3)
    # Rest roll of the feet: the fitted Boss rig's foot_l rest frame is rolled ~33 deg against the mannequin's (foot_r
    # ~7 deg); placing the NN's mannequin-frame rotation directly tilts the Boss's sole. As in the MetaHumans session's
    # fix, the feet and toes take the NN's motion relative to the mannequin rest on top of their own rest frame:
    # R = (Boss rest) (mannequin rest)^-1 R_nn, kept per bone as that rest delta (row matrix).
    rest_delta = {}
    if reference:
        mul = lambda A, B: [sum(A[3 * r + k] * B[3 * k + c] for k in range(3)) for r in range(3) for c in range(3)]
        tr = lambda A: [A[3 * c + r] for r in range(3) for c in range(3)]
        for n in ('foot_l', 'ball_l', 'foot_r', 'ball_r'):
            if n in names and n in reference['bones']:
                rest_delta[n] = [round(x, 9) for x in mul(bind[names.index(n)]['R'], tr(reference['bind'][reference['bones'].index(n)]['R']))]
    blob = struct.pack(f'<{3 * n_v}f', *[x / 100 for p in pos for x in p]) + struct.pack(f'<{len(indices)}I', *indices) \
        + struct.pack(f'<{4 * n_v}H', *skin_i) + struct.pack(f'<{4 * n_v}f', *skin_w)
    (OUT / f'skin_{key}.bin').write_bytes(blob)
    meta = {'source': str(fbx.name), 'vertices': n_v, 'indices': len(indices), 'bones': names,
            'parents': [index[bone_parent[b]] if bone_parent[b] is not None else -1 for b in order], 'nn': [NN.index(n) if n in NN else -1 for n in names],
            'bind': bind, 'groups': groups, 'materials': mats,
            'layout': {'position': [0, 3 * n_v], 'index': [12 * n_v, len(indices)], 'skinIndex': [12 * n_v + 4 * len(indices), 4 * n_v], 'skinWeight': [12 * n_v + 4 * len(indices) + 8 * n_v, 4 * n_v]},
            'nnOffsetErrorCm': check, 'restDelta': rest_delta}
    (OUT / f'skin_{key}.json').write_text(json.dumps(meta, separators=(',', ':')))
    worst = max(check.values()) if check else None
    print(f'{key}: {n_v} vertices, {len(indices) // 3} triangles, {len(names)} bones, {len(mats)} materials, unweighted {unweighted}, '
          f'NN bone offsets vs rig max {worst} cm, blob {len(blob) // 1024} KiB')
    return meta

uefn = export(ROOT / 'AgentSim/data/export/SKM_UEFN_Mannequin.fbx', 'uefn')
boss = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'Saved/BossUEFNCompatible/20260908_Stitched/SKM_Boss_UEFN_Fitted.fbx'
if boss.exists(): export(boss, 'boss', uefn)
else: print('boss FBX not found:', boss)
