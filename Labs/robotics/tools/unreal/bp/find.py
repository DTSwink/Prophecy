import sys, re; sys.path.insert(0, 'bp'); import bpg
gs = bpg.load(sys.argv[1]); pat = re.compile(sys.argv[2])
for gname, g in gs.items():
    for nid, n in g.items():
        if pat.search(n['title']):
            ex = [p for p in n['pins'] if p['name'] == 'execute']
            conn = bool(ex and ex[0]['links'])
            print(('CONN ' if conn else 'off  ') + gname + ' :: ' + bpg.show(n, g)[:330])
