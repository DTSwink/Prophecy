"""Convert the exported GLB geometry into a small JSON mesh the page can fetch:
positions as 16-bit fractions of the bounding box, normals as 16-bit, UVs as 16-bit, indices 16 or 32-bit; all base64."""
import json, struct, base64, sys, os, numpy as np
def read_glb(path):
    b = open(path, 'rb').read(); assert b[:4] == b'glTF'
    jl = struct.unpack('<I', b[12:16])[0]; J = json.loads(b[20:20 + jl]); off = 20 + jl; bl = struct.unpack('<I', b[off:off + 4])[0]; B = b[off + 8:off + 8 + bl]
    CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}; NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}
    def acc(i):
        a = J['accessors'][i]; bv = J['bufferViews'][a['bufferView']]; dt = CT[a['componentType']]; n = NC[a['type']]
        o = bv.get('byteOffset', 0) + a.get('byteOffset', 0); st = bv.get('byteStride', 0); cnt = a['count']
        if st and st != np.dtype(dt).itemsize * n:
            raw = np.frombuffer(B, np.uint8, cnt * st, o).reshape(cnt, st)[:, :np.dtype(dt).itemsize * n].copy(); arr = raw.view(dt).reshape(cnt, n)
        else: arr = np.frombuffer(B, dt, cnt * n, o).reshape(cnt, n)
        return arr.astype(np.float32 if dt == np.float32 else arr.dtype)
    P, N, U, I = [], [], [], []; base = 0
    for node in J['nodes']:
        if 'mesh' not in node: continue
        assert not any(k in node for k in ('matrix', 'rotation', 'scale', 'translation')), ('node transform', node)
        for pr in J['meshes'][node['mesh']]['primitives']:
            p = acc(pr['attributes']['POSITION']); P.append(p); N.append(acc(pr['attributes']['NORMAL'])); U.append(acc(pr['attributes']['TEXCOORD_0']))
            I.append(acc(pr['indices']).astype(np.uint32).ravel() + base); base += len(p)
    return np.concatenate(P), np.concatenate(N), np.concatenate(U), np.concatenate(I)
def conv(item):
    P, N, U, I = read_glb(f'bake/{item}.glb')
    # weld identical vertices (same place, normal and UV)
    key = np.concatenate([np.round(P * 1e5), np.round(N * 1e3), np.round(U * 1e5)], 1); _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    P, N, U, I = P[first], N[first], U[first], inv.ravel()[I].astype(np.uint32)
    lo = P.min(0); sz = np.maximum(P.max(0) - lo, 1e-9)
    q = np.round((P - lo) / sz * 65535).astype(np.uint16); n = np.round(np.clip(N, -1, 1) * 32767).astype(np.int16); u = np.round(np.clip(U, 0, 1) * 65535).astype(np.uint16)
    idx = I.astype(np.uint16) if len(P) < 65536 else I
    e = lambda a: base64.b64encode(a.tobytes()).decode()
    out = dict(v=1, count=int(len(P)), tris=int(len(I) // 3), min=[float(x) for x in lo], size=[float(x) for x in sz], index=16 if len(P) < 65536 else 32, pos=e(q), nrm=e(n), uv=e(u), idx=e(idx))
    json.dump(out, open(f'ui/models/{item}.json', 'w'), separators=(',', ':'))
    if os.path.exists(f'ui/models/{item}.glb'): os.remove(f'ui/models/{item}.glb')
    print(item, 'verts', len(P), 'tris', len(I) // 3, os.path.getsize(f'ui/models/{item}.json') // 1024, 'KB')
for it in sys.argv[1].split(','): conv(it)
