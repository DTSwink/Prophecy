import sys; sys.path.insert(0, 'bp'); import bpg
gs = bpg.load(sys.argv[1]); g = gs[sys.argv[2]]
for nid in sys.argv[3:]: print('\n'.join(bpg.expr(g, nid))); print()
