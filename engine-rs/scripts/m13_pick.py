"""M13 choices made by fixed rules (research_paper/v6_m13_first_games_preregistered.md, night plan). usage (repo root): m13_pick.py v6|combo
v6: the v6 shape with the most points on the 400 L6 seeds -> configs/P.json. combo: the opening if it gained at L7 + the second look (today's or the trained network) with more points at L6 -> configs/OD.json"""
import json, os, sys
import numpy as np
H = 'tmp/m13'; SE = ['blue', 'green', 'purple', 'yellow']
def points(p, lv, base, n, blocks=1):
    o = {}
    for k in range(blocks):
        f = f'{H}/games/{p}-L{lv}-{base + n * k}.moves.jsonl'
        for l in open(f) if os.path.exists(f) else (): g = json.loads(l); s = [g['scores'][c] for c in SE]; x = g['scores'][g['seat']]; o[g['seed'], g['seat']] = x - (sum(s) - x) / 3
    return float(np.mean(list(o.values()))) if len(o) == 4 * n * blocks else None
load = lambda p: json.load(open(f'{H}/configs/{p}.json'))
if sys.argv[1] == 'v6':
    r = {p: points(p, 6, 130000000, 400) for p in ('Cb', 'Cx', 'Ce', 'Cc')}; r = {p: x for p, x in r.items() if x is not None}; best = max(r, key=r.get) if r else 'Cb'
    json.dump(load(best), open(f'{H}/configs/P.json', 'w'), indent=1); print(best, json.dumps(r))
else:
    d, db = points('D', 6, 130000000, 50, 8), points('Db', 6, 130000000, 400); look = 'Db' if db is not None and db >= d else 'D'; c = load(look); a, o = points('A', 7, 132000000, 200), points('O', 7, 132000000, 200); opening = None not in (a, o) and o > a
    if opening: c['search']['openingLines'] = load('O')['search']['openingLines']
    json.dump(c, open(f'{H}/configs/OD.json', 'w'), indent=1); print('look', look, 'opening', 'new' if opening else 'v5.6')
