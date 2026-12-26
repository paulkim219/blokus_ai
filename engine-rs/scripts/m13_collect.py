"""M13 first training: gather stored Blokee games (moves + scores) into one file. Left out: seeds 108,600,000-108,603,199 (all test pairs and the reserved
M11g exam) and every seed from 119,000,000 on (M11 pilots, M12, M13). Duplicate games (same moves) count once. usage: m13_collect.py <out.npz>"""
import json, sys, os, hashlib, collections
from multiprocessing import Pool
import numpy as np
R = '/Users/paulkim/'; SE = ['blue', 'green', 'purple', 'yellow']
def files():
    for d in ('Blokee', 'Blokee-hybrid', 'Blokee-hb', 'Blokee-v56', 'Blokee-move4'):
        for p, _, f in os.walk(R + d + '/tmp'):
            for x in f:
                if x.endswith('.moves.jsonl'): yield os.path.join(p, x)
def one(p):
    out = []; bad = collections.Counter()
    for l in open(p):
        try: g = json.loads(l)
        except ValueError: bad['unreadable'] += 1; continue
        m, sc, sd = g.get('moves'), g.get('scores'), g.get('seed', 0)
        if not isinstance(m, list) or sc is None or not m or not isinstance(m[0], int): bad['format'] += 1; continue
        if 108600000 <= sd <= 108603199 or sd >= 119000000: bad['kept out'] += 1; continue
        if g.get('seatOrder', SE) != SE: bad['order'] += 1; continue
        s = [sc[k] for k in SE] if isinstance(sc, dict) else sc
        a = np.full(48, -2, np.int16); k = min(48, len(m)); a[:k] = m[:k]
        out.append((hashlib.blake2b(np.array(m, np.int16).tobytes(), digest_size=12).digest(), a, s, sd))
    return p, out, bad
if __name__ == '__main__':
    seen = {}; bad = collections.Counter(); by = collections.Counter()
    with Pool(4) as pool:
        for p, o, b in pool.imap_unordered(one, sorted(files()), 4):
            bad += b
            for h, a, s, sd in o:
                if h in seen: bad['duplicate'] += 1
                else: seen[h] = (a, s, sd); by[p.split('/')[3] + '/' + p.split('/')[5]] += 1
    M = np.stack([v[0] for v in seen.values()]); S = np.array([v[1] for v in seen.values()], np.int16); D = np.array([v[2] for v in seen.values()], np.int64)
    np.savez_compressed(sys.argv[1], moves=M, scores=S, seed=D); print(len(M), 'games kept;', dict(bad)); print(by.most_common(12)); print('scores range', S.min(), S.max(), 'early passes', (M[:, :32] == -1).sum(), 'short', (M[:, 40] == -2).sum())
