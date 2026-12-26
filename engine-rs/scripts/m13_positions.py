"""M13 positions for the branched games: own turns 4 to 8 of the opening-search games (v5.5e-turbo with 40 lines a colour against L6; seeds 131,000,000 on, never
used for a v6 test). usage: m13_positions.py <out.jsonl> <n> <seed> <games.out>..."""
import json, random, sys
random.seed(int(sys.argv[3])); G = [json.loads(l) for f in sys.argv[4:] for l in open(f)]; R = []; n = int(sys.argv[2])
# v5.6's own line gets weight 6: v6 will start from it (or from a line that wins the search, which plays the most games)
pool = random.choices(G, [6 if g['id'].endswith('-0') else 1 for g in G], k=3 * n); seen = set()
for g in pool:
    t = random.randint(4, 8); s = g['seat']; p = 4 * (t - 1) + s; k = (g['id'], g['seed'], t)
    if k in seen or p >= len(g['moves']) or g['moves'][p] < 0: continue
    seen.add(k); R.append(dict(id=f"{g['id']}-{g['seed']}-{t}", moves=g['moves'][:p], seat=s, seed=random.randrange(1, 2 ** 31)))
    if len(R) == n: break
open(sys.argv[1], 'w').write('\n'.join(map(json.dumps, R)) + '\n'); print(len(R), 'positions from', len(G), 'games')
