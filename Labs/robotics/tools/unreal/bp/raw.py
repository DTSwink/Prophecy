import sys
txt = open(sys.argv[1]).read().split('\n\n')
want = set(sys.argv[3:]); g = sys.argv[2]
for blk in txt:
    head = blk.strip().split('\n')[0]
    parts = head.split(' | ')
    if len(parts) >= 4 and parts[0].split('.')[-1] + ':' + parts[1] == g and parts[2] in want: print(blk.strip()); print()
