import struct, zlib, sys
def parse(path):
    d = open(path, 'rb').read(); ver = struct.unpack('<I', d[23:27])[0]; big = ver >= 7500
    def node(o):
        if big: end, n, plen = struct.unpack('<QQQ', d[o:o+24]); o += 24
        else: end, n, plen = struct.unpack('<III', d[o:o+12]); o += 12
        nl = d[o]; o += 1
        if end == 0: return None, o
        name = d[o:o+nl].decode(); o += nl
        props = []
        for _ in range(n):
            t = chr(d[o]); o += 1
            if t in 'YCIFDL':
                fmt = {'Y': '<h', 'C': '<?', 'I': '<i', 'F': '<f', 'D': '<d', 'L': '<q'}[t]; sz = struct.calcsize(fmt)
                props.append(struct.unpack(fmt, d[o:o+sz])[0]); o += sz
            elif t in 'fdlib':
                ln, enc, cl = struct.unpack('<III', d[o:o+12]); o += 12
                raw = d[o:o+cl]; o += cl
                if enc: raw = zlib.decompress(raw)
                fmt = {'f': 'f', 'd': 'd', 'l': 'q', 'i': 'i', 'b': 'b'}[t]
                props.append(list(struct.unpack('<%d%s' % (ln, fmt), raw)))
            elif t in 'SR':
                ln = struct.unpack('<I', d[o:o+4])[0]; o += 4; props.append(d[o:o+ln]); o += ln
        children = []
        while o < end:
            c, o2 = node(o)
            if c is None: o = o2; break
            children.append(c); o = o2
        return (name, props, children), end
    o = 27; top = []
    while o < len(d) - 200:
        nd, o2 = node(o)
        if nd is None: break
        top.append(nd); o = o2
    return top
def find(nodes, name):
    for n in nodes:
        if n[0] == name: yield n
        yield from find(n[2], name)
if __name__ == '__main__':
    top = parse(sys.argv[1])
    for g in find(top, 'Geometry'):
        v = next(find(g[2], 'Vertices'))[1][0]; idx = next(find(g[2], 'PolygonVertexIndex'))[1][0]
        xs, ys, zs = v[0::3], v[1::3], v[2::3]
        print('verts', len(v) // 3, 'poly idx', len(idx), 'bounds', [min(xs), max(xs)], [min(ys), max(ys)], [min(zs), max(zs)])
    for n in find(top, 'GlobalSettings'):
        for p in find(n[2], 'P'): print([x if not isinstance(x, bytes) else x.decode(errors='replace') for x in p[1]][:6])
    for m in find(top, 'Model'):
        print('model', [x.decode(errors='replace') if isinstance(x, bytes) else x for x in m[1]])
        for p in find(m[2], 'P'): print('   ', [x if not isinstance(x, bytes) else x.decode(errors='replace') for x in p[1]][:7])
