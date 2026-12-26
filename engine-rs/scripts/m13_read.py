"""M13 read-out (research_paper/v6_m13_first_games_preregistered.md). usage (repo root): m13_read.py shape|trained|opening|root [<player>] or m13_read.py blocks <player> <level> <first seed>:<seeds>...
Refuses incomplete blocks: nothing is read before every game of the comparison is played."""
import json, sys, os
import numpy as np
SE = ['blue', 'green', 'purple', 'yellow']; H = 'tmp/m13/games'; rng = np.random.default_rng(13)
def games(p, lv, bases, seeds):
    o = {}
    for f in [f'{H}/{p}-L{lv}-{b}.moves.jsonl' for b in bases]:
        for l in open(f) if os.path.exists(f) else ():
            g = json.loads(l); s = [g['scores'][c] for c in SE]; i = SE.index(g['seat']); m = max(s); o[g['seed'], i] = (s[i] - (sum(s) - s[i]) / 3, 100 * (s[i] == m) / s.count(m), g)
    miss = [(s, i) for s in seeds for i in range(4) if (s, i) not in o]
    if miss: sys.exit(f'{p} L{lv}: {len(miss)} of {4 * len(seeds)} games missing, no reading')
    return {k: v for k, v in o.items() if k[0] in set(seeds)}
def ci(v, u=''):
    v = np.asarray(v, float); b = v[rng.integers(0, len(v), (10000, len(v)))].mean(1); return f'{v.mean():+.2f}{u} [{np.percentile(b, 2.5):+.2f}, {np.percentile(b, 97.5):+.2f}] (error {v.std(ddof=1) / len(v) ** .5:.2f})'
def per(X, seeds, k=0): return np.array([np.mean([X[s, i][k] for i in range(4)]) for s in seeds])
def alone(n, X, seeds): print(f'  {n}: points {ci(per(X, seeds))}, firsts {np.mean(per(X, seeds, 1)):.1f}%, own score {np.mean([g[2]["scores"][g[2]["seat"]] for g in X.values()]):+.2f}')
def pair(n, B, A, seeds):
    d = per(B, seeds) - per(A, seeds); f = per(B, seeds, 1) - per(A, seeds, 1); half = len(d) // 2
    print(f'  {n}: {ci(d)}; firsts {ci(f, " pp")}; halves {d[:half].mean():+.2f} / {d[half:].mean():+.2f}; by colour', {SE[i]: round(float(np.mean([B[s, i][0] - A[s, i][0] for s in seeds])), 2) for i in range(4)}); return d.mean()
def early(X):
    """share of games whose fourth to eighth own moves were all placements, and the moves themselves"""
    return {k: g[2]['moves'][k[1] + 12:k[1] + 29:4] for k, g in X.items()}
what = sys.argv[1]; S = range(130000000, 130000400); B8 = [130000000 + 50 * k for k in range(8)]
if what == 'shape':
    P = {p: games(p, 6, B8, S) for p in 'ABCD'}; print(f'L6, {len(S)} paired seeds')
    for p in 'ABCD': alone(p, P[p], S)
    d = {q: pair(f'{q[0]} minus {q[1]}', P[q[0]], P[q[1]], S) for q in ('BA', 'CA', 'DA', 'CB', 'DC')}; E = {p: early(P[p]) for p in 'ABCD'}
    for q in ('BA', 'CA', 'DA', 'CB'): print(f'  {q[0]} and {q[1]}: first of the five moves equal in {100 * np.mean([E[q[0]][k][0] == E[q[1]][k][0] for k in E["A"]]):.0f}% of games, all five in {100 * np.mean([E[q[0]][k] == E[q[1]][k] for k in E["A"]]):.0f}%')
    print('SHAPE:', 'v6 LEADS (C >= A - 1.5)' if d['CA'] >= -1.5 else 'v6 ADVISES (as D)'); print("C's choices teach the second training:", d['CB'] >= .5); print('RED FLAG:', d['CB'] <= 0 and d['DA'] <= 0 and d['BA'] < 0 and d['CA'] < 0); print('D may join v5.7:', d['DA'] >= .3)
elif what == 'trained':
    n = sys.argv[2]; N, C, A = games(n, 6, [130000000], S), games('C', 6, B8, S), games('A', 6, B8, S); alone(n, N, S); x = pair(f'{n} minus C', N, C, S); pair(f'{n} minus A', N, A, S); print('at least +0.3 above today\'s network:', x >= .3)
elif what == 'near':  # the fixed extension rule: is the L7 difference within 0.6 of zero? (prints only yes or no)
    s = range(132000000, 132000200); d = float(np.mean(per(games(sys.argv[2], 7, [132000000], s), s) - per(games('A', 7, [132000000], s), s))); print('yes' if abs(d) <= .6 else 'no')
elif what == 'opening':
    n = sys.argv[2]
    ext = os.path.exists('tmp/m13/steps/A-L7-132000200.done')
    for lv, base, k in ((7, 132000000, 400 if ext else 200), (8, 132010000, 35)):
        s = range(base, base + k); b = [base, base + 200] if k == 400 else [base]; X, A = games(n, lv, b, s), games('A', lv, b, s); print(f'L{lv}, {k} paired seeds'); alone('A', A, s); alone(n, X, s); pair(f'{n} minus A', X, A, s)
elif what == 'root':
    s = range(130000000, 130000800); W, A = games('W', 6, [130000000, 130000400], s), games('A', 6, B8 + [130000400], s); alone('A', A, s); alone('W', W, s); x = pair('W minus A', W, A, s); print('may join v5.7:', x >= .3)
elif what == 'blocks':  # complete blocks of a player at L7 or L8 against Pro on the same seeds
    n, lv = sys.argv[2], int(sys.argv[3]); b = [tuple(map(int, x.split(':'))) for x in sys.argv[4:]]; s = [q for a, k in b for q in range(a, a + k)]
    X, A = games(n, lv, [a for a, _ in b], s), games('A', lv, [{7: 132000000, 8: 132010000}[lv]], s); print(f'L{lv}, {len(s)} paired seeds'); alone('A', A, s); alone(n, X, s); pair(f'{n} minus A', X, A, s)
