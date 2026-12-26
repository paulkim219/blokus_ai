"""M13 opening search on the PC (rules: research_paper/v6_m13_first_games_preregistered.md). usage (repo root): m13_search.py <lines.json> <stop unix s> <threads>
Three stages a colour: 40 lines x 55 seeds, best 12 x 137, best 4 x 412; v5.6's line (0) stays in. Resumable. Writes tmp/m13/open/result.json."""
import json, subprocess, sys, os, time, collections
import numpy as np
W = os.environ.get('M13_OPEN', 'tmp/m13/open'); H = os.path.expanduser('~/src/'); L = json.load(open(sys.argv[1])); SE = ['blue', 'green', 'purple', 'yellow']; STOP = int(sys.argv[2])
def games(k):
    G = collections.defaultdict(dict)
    for j in range(k + 1):
        if os.path.exists(f'{W}/s{j}.out'):
            for l in open(f'{W}/s{j}.out'): g = json.loads(l); G[g['id']][g['seed']] = g['points']
    return G
def diff(G, s, i):
    a, b = G[f'{s}-0'], G[f'{s}-{i}']; k = sorted(a.keys() & b.keys()); d = np.array([b[x] - a[x] for x in k]); return d.mean() if len(d) else -99, d.std(ddof=1) / len(d) ** .5 if len(d) > 2 else 99, len(d)
alive = {s: list(range(40)) for s in range(4)}; res = {}
for k, (keep, n) in enumerate(((40, 55), (12, 137), (4, 412))):
    if k:
        G = games(k - 1); alive = {s: [0] + sorted([i for i in alive[s] if i], key=lambda i: -diff(G, s, i)[0])[:keep - 1] for s in range(4)}
        print(time.strftime('%T'), 'stage', k + 1, {SE[s]: [(i, round(diff(G, s, i)[0], 1)) for i in alive[s][1:5]] for s in range(4)}, flush=True)
    with open(f'{W}/s{k}.jobs', 'w') as f:
        for x in range(n):
            for s in range(4):
                for i in alive[s]: f.write(json.dumps(dict(id=f'{s}-{i}', seed=131000000 + 10000 * k + x, seat=s, line=L[SE[s]]['lines'][i])) + '\n')
    r = subprocess.run([os.environ.get('M13_RUNNER', 'tmp/m13/bin/m13_openings'), 'tmp/m13/configs/turbo.json', H + 'pentobi-build/pentobi_gtp/pentobi-gtp', H + 'pentobi/opening_books/book_classic.blksgf', '6', sys.argv[3], f'{W}/s{k}.jobs', f'{W}/s{k}.out', str(STOP)], stderr=open(f'{W}/s{k}.log', 'a'))
    assert r.returncode == 0, f'stage {k} failed'
G = games(2)
for s in range(4):
    c = []
    for i in alive[s][1:]:
        d, e, n = diff(G, s, i); post = (d / e ** 2 - 1.0 / 1.5 ** 2) / (1 / e ** 2 + 1 / 1.5 ** 2); c.append(dict(line=i, diff=round(d, 2), error=round(e, 2), n=n, shrunk=round(post, 2), kind=L[SE[s]]['why'][i], moves=L[SE[s]]['lines'][i]))
    c.sort(key=lambda x: -x['shrunk']); res[SE[s]] = dict(switch=bool(c[0]['shrunk'] > 0), best=c[0], all=c, v56=L[SE[s]]['lines'][0])
res['complete'] = all(len(G[f'{s}-{i}']) >= 412 for s in range(4) for i in alive[s]); json.dump(res, open(W + '/result.json', 'w'), indent=1); print(time.strftime('%T'), 'DONE', json.dumps({k: (v['switch'], v['best']) if isinstance(v, dict) else v for k, v in res.items()}), flush=True)
