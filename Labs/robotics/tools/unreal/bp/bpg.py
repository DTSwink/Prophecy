# parse the Prophecy.Sword.AuditCollisionGraph dump: nodes per graph, pins with defaults and links
import re, sys, collections
def load(path):
    raw = open(path, 'rb').read()
    txt = raw.decode('utf-16') if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else raw.decode('utf-8')
    graphs = collections.defaultdict(dict); cur = None
    for line in txt.splitlines():
        if line.startswith('/Game/') or line.startswith('/Script/'):
            parts = line.split(' | ')
            if len(parts) >= 4:
                g, nid, title = parts[0].split('.')[-1] + ':' + parts[1], parts[2], ' | '.join(parts[3:])
                cur = {'id': nid, 'title': title, 'graph': g, 'pins': []}; graphs[g][nid] = cur; continue
        m = re.match(r'^\s{2}(.*?)=(.*?)\s*(?:None|[\w/.:_]+)?\s->\s?(.*)$', line)
        if cur is not None and line.startswith('  ') and ' -> ' in line or (cur is not None and line.rstrip().endswith('->')):
            name, rest = line.strip().split('=', 1) if '=' in line else (line.strip(), '')
            dflt, _, links = rest.partition('->')
            links = links.split()
            dflt = dflt.strip()
            for suf in (' None', ):
                if dflt.endswith(suf): dflt = dflt[:-len(suf)]
            cur['pins'].append({'name': name.strip(), 'default': dflt.strip(), 'links': [tuple(l.rsplit('.', 1)) if '.' in l else (l, '') for l in links]})
    return graphs
EXEC_OUT = re.compile(r'^(then(_\d+)?|else|Completed|Loop Body|True|False|A|B|Exec|OutputPin|Finished|Update|Cast Failed|Is Valid|Is Not Valid|.*then.*)$')
def exec_next(node):
    out = []
    for p in node['pins']:
        if p['name'] in ('execute', 'self') : continue
        for (n, pin) in p['links']:
            if pin in ('execute', 'InputPin', 'exec') or pin.startswith('execute'): out.append((p['name'], n))
    return out
def show(node, g, depth=0):
    s = '  ' * depth + f"[{node['id']}] {node['title']}"
    vals = []
    for p in node['pins']:
        if p['name'] in ('execute', 'then', 'self', '__WorldContext', 'WorldContextObject'): continue
        if any(pin in ('execute', 'InputPin') for _, pin in p['links']): continue
        if p['links']: vals.append(f"{p['name']}<-{','.join(n + '.' + pin for n, pin in p['links'])}")
        elif p['default'] not in ('', 'None'): vals.append(f"{p['name']}={p['default']}")
    return s + ('  {' + '; '.join(vals) + '}' if vals else '')
def trace(graphs, gname, start, maxn=400):
    g = graphs[gname]; seen = set(); out = []
    def walk(nid, d):
        if nid in seen or nid not in g or len(out) > maxn: 
            if nid in seen: out.append('  ' * d + f'(-> {nid} again)')
            return
        seen.add(nid); node = g[nid]; out.append(show(node, g, d))
        nx = exec_next(node)
        for i, (pin, n) in enumerate(nx):
            if len(nx) > 1: out.append('  ' * (d + 1) + f'<{pin}>')
            walk(n, d + 1 + (len(nx) > 1))
    walk(start, 0); return out
if __name__ == '__main__':
    gs = load(sys.argv[1])
    if len(sys.argv) == 2:
        for k, v in gs.items(): print(len(v), k)
    else:
        g = sys.argv[2]
        if len(sys.argv) > 3: print('\n'.join(trace(gs, g, sys.argv[3])))
        else:
            for nid, n in gs[g].items(): print(show(n, gs[g]))
def expr(g, nid, pin=None, depth=0, maxd=7, seen=None):
    # data expression feeding node nid (all non-exec input pins), as an indented tree
    seen = seen or set(); node = g.get(nid); out = []
    if node is None: return ['  ' * depth + f'?{nid}']
    if node['title'].startswith('Event '): return ['  ' * depth + f"{node['title']} .{pin}"]
    if nid in seen or depth > maxd: return ['  ' * depth + f'({nid} {node["title"]} ...)']
    seen = seen | {nid}
    out.append('  ' * depth + f"{node['title']} [{nid}]" + (f' .{pin}' if pin else ''))
    for p in node['pins']:
        if p['name'] in ('execute', 'then', 'self', '__WorldContext', 'WorldContextObject', 'else', 'OutputPin'): continue
        if p['name'].startswith('then_'): continue
        srcs = [(n, pp) for n, pp in p['links'] if pp not in ('execute', 'InputPin') and n in g]
        # only inputs: a link to another node's output; heuristic: the other node lists us back in an output-named pin
        ins = []
        for n, pp in srcs:
            other = g[n]
            if any(op['name'] == pp for op in other['pins']) and pp in ('ReturnValue', 'Output', 'OutputPin', 'AsProphecy Agent', 'bSuccess') or pp.startswith('Return') or pp in ('OutputPin',) or other['title'].startswith('Get ') or 'debug float' in pp or pp.startswith('Hit_') or pp in ('Other', 'OtherComp', 'MyComp', 'HitLocation', 'NormalImpulse', 'Index', 'Array Element', 'Output_Location', 's', 'b', 'v\'', 'Agent'):
                ins.append((n, pp))
        if ins:
            out.append('  ' * (depth + 1) + f"{p['name']} <-")
            for n, pp in ins: out += expr(g, n, pp, depth + 2, maxd, seen)
        elif p['default'] not in ('', 'None') and not p['links']:
            out.append('  ' * (depth + 1) + f"{p['name']} = {p['default']}")
    return out
