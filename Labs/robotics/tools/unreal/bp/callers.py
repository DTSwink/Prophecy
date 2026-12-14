import sys; sys.path.insert(0, 'bp'); import bpg
gs = bpg.load(sys.argv[1]); g = gs[sys.argv[2]]
def preds(nid):
    n = g[nid]; ex = [p for p in n['pins'] if p['name'] in ('execute', 'InputPin')]
    return [m for p in ex for m, pp in p['links'] if m in g]
def chain(nid, d=0, seen=None):
    seen = seen or set()
    if nid in seen or d > 60: return
    seen.add(nid); n = g[nid]
    ps = preds(nid)
    if n['title'].startswith('Event') or n['title'].startswith('Custom') or 'FunctionEntry' in nid or not ps:
        print('  ' * 0 + f'root: [{nid}] {n["title"]} (depth {d})'); return
    for m in ps: chain(m, d + 1, seen)
for a in sys.argv[3:]: print(a, g[a]['title']); chain(a); print()
