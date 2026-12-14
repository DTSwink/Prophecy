import sys, re; sys.path.insert(0, 'bp'); import bpg
gs = bpg.load(sys.argv[1]); g = gs[sys.argv[2]]
OUT = {'ReturnValue', 'OutputPin', 'Output', 'bSuccess', 'LinearVelocityCmPerSecond', 'AngularVelocityRadiansPerSecond', 'WorldTransform', 's', 'b', 'Attack', 'PreviousAttackName', 'bArmed', 'bHit', 'PolicyFrame', 'bHalfAttack', 'WorldRoots', 'TimeOffsetsSeconds', 'Index', 'Array Element', 'Output_Location', 'LinearVelocity', 'AngularVelocity'}
def isout(m, p):
    n = g[m]; t = n['title']
    return p in OUT or p.endswith("'") or p.startswith('As') or t.startswith('Event ') or t.startswith('Get ') or 'debug float' in p or p.startswith('Hit_') or p in ('Other', 'OtherComp', 'MyComp', 'HitLocation', 'NormalImpulse')
def up(nid, d=0, seen=set(), via=''):
    n = g[nid]; pad = '  ' * d
    if nid in seen: print(pad + f"{via}({n['title']} [{nid}] above)"); return
    seen.add(nid)
    lits = []; kids = []
    for p in n['pins']:
        if p['name'] in ('execute', 'then', 'self', '__WorldContext', 'WorldContextObject', 'else') or p['name'].startswith('then_'): continue
        src = [(m, pp) for m, pp in p['links'] if m in g and isout(m, pp) and not (p['name'] in OUT or p['name'].endswith("'"))]
        if src: kids.append((p['name'], src))
        elif not p['links'] and p['default'] not in ('', 'None') and p['name'] not in OUT: lits.append(f"{p['name']}={p['default']}")
    print(pad + f"{via}{n['title']} [{nid}]" + (('  ' + '; '.join(lits)) if lits else ''))
    if n['title'].startswith('Event ') or n['title'].startswith('Get '): return
    for name, src in kids:
        for m, pp in src: up(m, d + 1, seen, f'{name} <- .{pp}: ')
for a in sys.argv[3:]: up(a); print()
