"""M13: the stored test pairs (M12 labels/pairs.json) with their positions, for the training machine. usage: m13_pairs.py <out.npz>"""
import sys; sys.path.insert(0, '/Users/paulkim/Blokee/docs/roadmap-2026-12/round5/b'); sys.dont_write_bytecode = True
from boards import *
Q = json.load(open(ROOT + 'tmp/m12/labels/pairs.json')); G = load('mac-m7c/games/confirm-pro-control.moves.jsonl'); G2 = load('mac-m11g/games/new*-pro-control.moves.jsonl')
M = np.full((len(Q), 48), -2, np.int16); arms = sorted({q['arm'] for q in Q}); d = np.array([q['d'] for q in Q], float); arm = np.array([arms.index(q['arm']) for q in Q])
for i, q in enumerate(Q):
    assert q['seed'] < 108602000; g = G.get((q['seed'], q['seat'])) or G2[(q['seed'], q['seat'])]; M[i, :q['ply']] = g['moves'][:q['ply']]; assert g['moves'][q['ply']] in (q['a'], q['b'])
for k in range(len(arms)): d[arm == k] -= d[arm == k].mean()
np.savez_compressed(sys.argv[1], prefix=M, ply=[q['ply'] for q in Q], seat=[SEATS.index(q['seat']) for q in Q], a=[q['a'] for q in Q], b=[q['b'] for q in Q], d=d, seed=[q['seed'] for q in Q], set=[q['set'] for q in Q], l9=[q.get('l9') if q.get('l9') is not None else -1 for q in Q]); print(len(Q), arms)
