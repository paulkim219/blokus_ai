"""M12 read-out (research_paper/v56_m12_release_and_l9_test_preregistered.md). usage: m12_read.py release|l9|labels|timing <dir>...
Refuses incomplete blocks."""
import json, sys, glob, os
import numpy as np
SE = ['blue', 'green', 'purple', 'yellow']; rng = np.random.default_rng(12)
def games(dirs, name, seeds):
    o = {}
    for d in dirs:
        for f in glob.glob(f'{d}/games/{name}*.moves.jsonl'):
            for l in open(f):
                g = json.loads(l); s = [g['scores'][c] for c in SE]; i = SE.index(g['seat']); m = max(s)
                o[g['seed'], i] = (s[i] - (sum(s) - s[i]) / 3, 100 * (s[i] == m) / s.count(m), g)
    miss = [(s, i) for s in seeds for i in range(4) if (s, i) not in o]
    if miss: sys.exit(f'{name}: {len(miss)} of {4 * len(seeds)} games missing, no reading')
    return o
def ci(v):
    v = np.asarray(v, float); b = v[rng.integers(0, len(v), (10000, len(v)))].mean(1)
    return f'{v.mean():+.2f} [{np.percentile(b, 2.5):+.2f}, {np.percentile(b, 97.5):+.2f}] (error {v.std(ddof=1) / len(v) ** .5:.2f}, {len(v)} seeds)'
def pair(dirs, a, b, level, seeds, tag):
    A, B = games(dirs, f'{a}-L{level}-{tag}', seeds), games(dirs, f'{b}-L{level}-{tag}', seeds)
    m = lambda X, k: [np.mean([X[s, i][k] for i in range(4)]) for s in seeds]
    print(f'L{level}: {a} {ci(m(A, 0))} first {np.mean(m(A, 1)):.1f}%\n    {b} {ci(m(B, 0))} first {np.mean(m(B, 1)):.1f}%')
    d, f = np.subtract(m(B, 0), m(A, 0)), np.subtract(m(B, 1), m(A, 1))
    print(f'    {b} minus {a}: points {ci(d)}\n    first places, pp: {ci(f)}')
    print('    by colour:', {SE[i]: round(float(np.mean([B[s, i][0] - A[s, i][0] for s in seeds])), 2) for i in range(4)})
    return A, B, d.mean(), f.mean()
what, dirs = sys.argv[1], sys.argv[2:]
if what == 'release':
    _, B7, d7, f7 = pair(dirs, 'v55e', 'v56', 7, range(121000000, 121000100), 'rel')
    _, B8, d8, _ = pair(dirs, 'v55e', 'v56', 8, range(121010000, 121010035), 'rel')
    tab = [(23485, 29194), (28147, 24082), (23808, 28431), (24474, 28881)]
    bad = [k for B in (B7, B8) for k, x in B.items() if x[2]['moves'][k[1]] != tab[k[1]][0]]
    print('games whose first move is not the table\'s standard placement:', len(bad))
    print('RELEASE RULE:', 'PASS' if d7 > 0 and d8 >= -2 and f7 >= -3 else 'FAIL', f'(L7 {d7:+.2f} > 0, L8 {d8:+.2f} >= -2.0, L7 firsts {f7:+.1f} >= -3)')
elif what == 'l9':
    A, B, d, _ = pair(dirs, 'v56', 'v56L9', 7, range(121020000, 121020080), 'live')
    p = [(x, SE.index(g[2]['seat'])) for g in B.values() for x in g[2]['proxied']]; n = len(p)
    r = [next((j for j, o in enumerate(x['ours']) if o[0] == x['played']), 9) for x, _ in p]
    print(f'    level 9 took {n} decisions: Pro\'s first choice {100 * r.count(0) / n:.0f}%, second {100 * r.count(1) / n:.0f}%, third to fifth {100 * sum(2 <= j <= 4 for j in r) / n:.0f}%, outside the five {100 * r.count(9) / n:.0f}%; {np.mean([x["ms"] for x, _ in p]) / 1000:.0f} s a move')
    print('LEVEL 9 RULE:', 'GO' if d >= 1 else 'STOP' if d <= 0 else 'UNDECIDED', f'({d:+.2f}; go at +1.0, stop at 0)')
elif what == 'labels':
    base = dirs[0]; P = json.load(open(f'{base}/labels/pairs.json')); L = {}
    for l in open(f'{base}/labels/L7.jsonl'):
        x = json.loads(l); L[x['seed'], x['lone'], x['ply']] = x['pentobi']
    out = {}
    for name, sel in (('set 1 (has L9 labels)', lambda r: r['set'] == 1), ('set 2 (M11g 800-1,999)', lambda r: r['set'] == 2), ('both', lambda r: True)):
        q = [r for r in P if sel(r)]; miss = sum((r['seed'], r['seat'], r['ply']) not in L for r in q)
        if miss: sys.exit(f'{name}: {miss} labels missing, no reading')
        mean = {a: np.mean([r['d'] for r in q if r['arm'] == a]) for a in {r['arm'] for r in q}}
        def edge(pick, only):
            v, s = [], []
            for r in q:
                w = pick(r); sg = 1 if w == r['b'] else -1 if w == r['a'] else 0
                if only and not sg: continue
                v.append(sg * (r['d'] - mean[r['arm']])); s.append(r['seed'])
            u, i = np.unique(s, return_inverse=True); a, b = np.bincount(i, v), np.bincount(i); W = rng.multinomial(len(u), np.ones(len(u)) / len(u), 4000); z = (W @ a) / (W @ b)
            return f'{np.mean(v):+.2f} [{np.percentile(z, 2.5):+.2f}, {np.percentile(z, 97.5):+.2f}] ({len(v)} pairs, {len(u)} seeds)'
        l7 = lambda r: L[r['seed'], r['seat'], r['ply']]
        print(name, '\n    L7 per disagreement', edge(l7, False), '\n    L7 where it decides', edge(l7, True))
        if 'set 1' in name: print('    L9 per disagreement', edge(lambda r: r['l9'], False), '\n    L9 where it decides', edge(lambda r: r['l9'], True), f"\n    L7 and L9 name the same move: {100 * np.mean([l7(r) == r['l9'] for r in q]):.0f}%")
elif what == 'timing':
    t = {c: [[json.loads(l) for l in open(f)] for f in sorted(glob.glob(f'{dirs[0]}/timing/{c}-*.out'))] for c in ('eager', 'compact')}
    m = {c: [np.mean([x['us'] for x in r]) / 1000 for r in v] for c, v in t.items()}
    print({c: [round(x) for x in v] for c, v in m.items()}, 'ms a move; compact over ordinary %.3f' % (np.mean(m['compact']) / np.mean(m['eager'])))
    print('TIME RULE:', 'PASS' if np.mean(m['compact']) <= 1.05 * np.mean(m['eager']) else 'FAIL')
