import re, sys
from collections import defaultdict
path, start, end = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
lines = open(path).read().split('\n')[start-1:end]
pat = re.compile(r'^([\s+!:|]*?)(\d+) (.*)$')
nodes = []
for l in lines:
    m = pat.match(l)
    if not m: continue
    depth = len(m.group(1)); cnt = int(m.group(2)); name = m.group(3)
    fn = re.sub(r'\s+\(in .*', '', name)
    fn = re.sub(r'_RN[a-zA-Z]*?Cs[0-9A-Za-z]+_\d', '', fn)  # crude demangle prefix
    src = re.search(r'\]\s+(\S+:\d+)$', name)
    nodes.append((depth, cnt, fn, src.group(1) if src else ''))
selfc = defaultdict(int); incl = defaultdict(int); byline = defaultdict(int)
stack = []
for i, (d, c, fn, src) in enumerate(nodes):
    while stack and stack[-1][0] >= d: stack.pop()
    if fn not in [s[1] for s in stack]: incl[fn] += c
    stack.append((d, fn))
    kids = 0
    for d2, c2, _, _ in nodes[i+1:]:
        if d2 <= d: break
    # children = next lines with smallest depth > d until depth <= d
    j = i + 1; cd = None
    while j < len(nodes) and nodes[j][0] > d:
        if cd is None: cd = nodes[j][0]
        if nodes[j][0] == cd: kids += nodes[j][1]
        j += 1
    selfc[fn] += c - kids; byline[(fn[-40:], src)] += c - kids
tot = nodes[0][1]
print('total', tot)
print('--- self')
for fn, c in sorted(selfc.items(), key=lambda x: -x[1])[:30]: print(f'{100*c/tot:6.2f}% {fn[:110]}')
print('--- inclusive')
for fn, c in sorted(incl.items(), key=lambda x: -x[1])[:45]: print(f'{100*c/tot:6.2f}% {fn[:110]}')
print('--- self by line')
for (fn, src), c in sorted(byline.items(), key=lambda x: -x[1])[:40]: print(f'{100*c/tot:6.2f}% {src:22s} {fn}')
