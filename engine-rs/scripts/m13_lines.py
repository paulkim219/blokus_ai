"""M13 opening candidates: 40 lines a colour. Line 0 is v5.6's (two table moves, then its usual third). Half of the rest keep v5.6's first two moves and
change the third; the others start differently (their third move is the engine's own shortcut). Sources: today's network, Pentobi's own openings in stored
games (shrunken result), and the engine's shortcut list. usage: m13_lines.py <out.json>"""
import sys, json, glob, collections
sys.path.insert(0, '/Users/paulkim/Blokee/docs/roadmap-2026-12/round5/b'); sys.dont_write_bytecode = True
from boards import *
import onnxruntime as ort
so = ort.SessionOptions(); so.intra_op_num_threads = 3; so.inter_op_num_threads = 1
S = ort.InferenceSession(ROOT + 'engine-rs/models/v5.5e-net.fp32.onnx', so, providers=['CPUExecutionProvider']); names = raw['pieceNames']
def teacher(P, s):
    out = []
    for i in range(0, len(P), 32):
        q = P[i:i + 32]; out.append(S.run(['teacher'], dict(zip(('planes', 'hands', 'seat'), net_inputs(np.stack([p.own for p in q]), np.stack([p.hand for p in q]), np.full(len(q), s)))))[0])
    return np.concatenate(out)
def prefs(P, s):
    """mean log-preference per placement over positions, and the share of positions where it is legal"""
    t = teacher(P, s); occ, e, c = halo(np.stack([p.own for p in P])); tot = np.zeros(NP); n = np.zeros(NP)
    for i, p in enumerate(P):
        L = np.where(legal(occ[i], e[i, s], c[i, s], p.hand[s]))[0]; x = t[i][POLICY[s][L]].astype(float); x -= x.max(); x -= np.log(np.exp(x).sum()); tot[L] += np.maximum(x, -12); n[L] += 1
    return np.where(n > 0, tot / np.maximum(n, 1), -99), n / len(P)
v56 = [json.loads(l) for f in glob.glob(ROOT + 'tmp/m12*/games/v56-L*.moves.jsonl') for l in open(f)]
# Pentobi's own two-move openings in stored games (no reserved seeds): result over its seat's mean, shrunk with prior SD 1.5 and game SD 13; five-square pieces only
G = {}
for f in ['mac-m7/games/screen-pro-control', 'mac-m7c/games/confirm-pro-control'] + [f'mac-m11g/games/new{i}-pro-control' for i in range(24)] + ['m12/games/v56-L7-live-121020000']:
    for l in open(ROOT + f'tmp/{f}.moves.jsonl'):
        g = json.loads(l)
        if g['seed'] < 108602000 or g['seed'] > 120000000: G[g['seed'], g['seat']] = g
print(len(G), 'stored games')
out = {}
for s in range(4):
    mine = [g for g in v56 if g['seat'] == SEATS[s]]; first = collections.Counter(tuple(g['moves'][s:s + 9:4]) for g in mine).most_common(3); inc = first[0][0]; assert first[0][1] >= .95 * len(mine), first
    lines = [list(inc)]; why = ['v5.6']
    # new third moves
    P3 = [replay(g['moves'], 8 + s) for g in mine[:128]]; lp, ok = prefs(P3, s); used = collections.Counter({PIECE[inc[2]]: 1})
    order = [m for m in np.argsort(-lp) if ok[m] >= .97 and m != inc[2] and SIZE[m] == 5]
    for cap in (1, 2, 3, 4):
        for m in order:
            if len(lines) < 20 and used[PIECE[m]] < cap and [*inc[:2], int(m)] not in lines: lines.append([*inc[:2], int(m)]); why.append('third'); used[PIECE[m]] += 1
    # new starts: Pentobi's best (shrunk) then the network's, at most three a first move
    D = collections.defaultdict(list); base = collections.defaultdict(list)
    for g in G.values():
        if g['seat'] == SEATS[s]: continue
        v = [g['scores'][k] for k in SEATS]; x = v[s] - (sum(v) - v[s]) / 3; base[g['seat']].append(x); D[g['moves'][s], g['moves'][s + 4]].append((g['seat'], x))
    mu = {k: np.mean(v) for k, v in base.items()}; sh = {k: sum(x - mu[t] for t, x in v) / (len(v) + (13 / 1.5) ** 2) for k, v in D.items() if len(v) >= 15}
    P1 = [replay(g['moves'], s) for g in mine[:24]]; l1, o1 = prefs(P1, s); cand = []
    for a in [m for m in np.argsort(-l1) if o1[m] >= .97 and SIZE[m] == 5][:12]:
        Q = []
        for g in mine[:24]:
            p = replay(g['moves'], s); p.play(s, int(a))
            try:
                for k in range(s + 1, s + 4): p.play(k % 4, g['moves'][k])
            except AssertionError: continue
            Q.append(p)
        l2, o2 = prefs(Q, s); cand += [(l1[a] + l2[b], int(a), int(b)) for b in [m for m in np.argsort(-l2) if o2[m] >= .97 and SIZE[m] == 5][:6]]
    pent = [k for k in sorted(sh, key=lambda k: -sh[k]) if sh[k] > 0 and SIZE[k[0]] == SIZE[k[1]] == 5]; nets = [(a, b) for _, a, b in sorted(cand, reverse=True)]; fm = collections.Counter(); seen = {tuple(inc[:2])}
    def add(pool, n, tag, cap):
        k = 0
        for a, b in pool:
            if k == n or len(lines) == 40: break
            if (a, b) in seen or fm[a] >= cap: continue
            seen.add((a, b)); fm[a] += 1; lines.append([int(a), int(b)]); why.append(tag); k += 1
    add(pent, 10, 'pentobi', 3); add(nets, 40, 'network', 3); add(nets, 40, 'network', 6); add(pent, 40, 'pentobi', 9)
    out[SEATS[s]] = dict(lines=lines, why=why); nm = lambda l: '-'.join(names[PIECE[m]] for m in l)
    print(SEATS[s], len(lines), collections.Counter(why), 'incumbent', nm(inc), inc, '| thirds', ' '.join(names[PIECE[l[2]]] for l, w in zip(lines, why) if w == 'third'), '| starts', ' '.join(nm(l) for l, w in zip(lines, why) if w in ('pentobi', 'network')))
    assert len(lines) == 40 and len({tuple(l) for l in lines}) == 40
json.dump(out, open(sys.argv[1], 'w'))
