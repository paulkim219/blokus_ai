"""M13 first v6 training: teach a copy of today's network (H1-A) to judge a board by the *real board later* and by the final score.
`later`: the untouched network's own margin readings of the same game 1, 2, ... rounds on, up to our turn 10 (ply 40), weights 0.7^(j-1). `margins`: the final
margin. The teacher policy is held to today's over the legal moves. Games: tmp/m13/games.npz (no test pair, exam, M12 or M13 seed); validation: seeds ending in 8.
usage (repo root): m13_train.py read|train|pairs|export ..."""
import argparse, json, os, sys, time
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F
sys.path.insert(0, os.path.dirname(__file__))
from h1_data import Tables, legal_mask
from model import ARMS, cosine
from policy_index import PolicyIndex
from train import EMA
dev = torch.device('cuda'); W = 'tmp/m13/train'; T0, T1, TR = 13, 40, 36  # readings at plies 13..40, training boards at 13..36
torch.backends.cudnn.benchmark = True; torch.backends.cuda.matmul.allow_tf32 = True

class Data:
    def __init__(s):
        pi = PolicyIndex('ml/data/placements.json'); s.t = Tables(pi, dev); c = np.concatenate([pi.cells, np.full((1, 5), 400)]); p = np.append(pi.piece, 21)
        s.cells = torch.tensor(c, device=dev); s.piece = torch.tensor(p, device=dev); s.none = len(p) - 1; s.pi = pi
    def boards(s, moves, ply):
        """moves (B,48) placement ids (negative: none), ply (B,): own (B,4,400) float, hand (B,4,21) float, absolute seats"""
        b = len(moves); k = torch.arange(48, device=dev); m = torch.where((k < ply[:, None]) & (moves >= 0), moves, s.none); seat = (k % 4).expand(b, 48)
        own = torch.zeros(b, 4 * 401, device=dev); own.scatter_(1, (seat[..., None] * 401 + s.cells[m]).view(b, -1), 1.0)
        hand = torch.ones(b, 4 * 22, device=dev); hand.scatter_(1, seat * 22 + s.piece[m], 0.0)
        return own.view(b, 4, 401)[..., :400], hand.view(b, 4, 22)[..., :21]
    def encode(s, own, hand, mover):
        t = s.t; b = len(own); rel = (mover.view(b, 1) + torch.arange(4, device=dev)) % 4
        o = own.gather(1, rel.view(b, 4, 1).expand(b, 4, 400)).gather(2, t.source[mover].view(b, 1, 400).expand(b, 4, 400)).view(b, 4, 20, 20)
        occ = o.sum(1, keepdim=True).clamp(max=1); edge = (F.conv2d(o, t.orth, padding=1, groups=4) > 0).float() * (1 - o); corner = (F.conv2d(o, t.diag, padding=1, groups=4) > 0).float() * (1 - o)
        op = corner * (1 - occ) * (1 - edge); un = (o.flatten(2).sum(2) == 0).float().view(b, 4, 1, 1); op = torch.maximum(op, t.homes[mover].view(b, 4, 20, 20) * (1 - occ) * un)
        return torch.cat([o, edge, op, 1 - occ], 1), hand.gather(1, rel.view(b, 4, 1).expand(b, 4, 21))
def rel_seats(mover): return (mover.view(-1, 1) + torch.arange(4, device=dev)) % 4

class V6(nn.Module):
    """ResNet3 with one more head on the global features: `later`, the margin on the real board later (per relative seat, /20)."""
    version = 3
    def __init__(s, width=96, blocks=8):
        super().__init__(); from model import ResNet3
        s.net = ResNet3(width=width, blocks=blocks); s.later = nn.Sequential(nn.Linear(width, 256), nn.GELU(), nn.Linear(256, 4)); s.net.glob.register_forward_hook(lambda m, i, o: setattr(s, '_g', o))
    def forward(s, planes, hands, seat):
        o = s.net(planes, hands, seat); o['later'] = s.later(F.gelu(s._g)).float(); return o
def today():
    ck = torch.load('tmp/m13/h1-A.pt', map_location=dev); m = ARMS[ck['arm']]().to(dev); m.load_state_dict(ck['state']); return m.eval()

@torch.no_grad()
def read():
    z = np.load('tmp/m13/games.npz'); M = torch.tensor(z['moves'].astype(np.int64)); D = Data(); m = today().to(memory_format=torch.channels_last); n = len(M); R = np.zeros((n, T1 - T0 + 1, 4), np.float16); t0 = time.time()
    for a in range(0, n, 4096):
        mv = M[a:a + 4096].to(dev)
        for t in range(T0, T1 + 1):
            ply = torch.full((len(mv),), t, device=dev); mover = ply % 4; p, h = D.encode(*D.boards(mv, ply), mover)
            with torch.autocast('cuda', torch.float16): x = body(m, p.to(memory_format=torch.channels_last), h, mover)
            out = torch.zeros(len(mv), 4, device=dev).scatter_(1, rel_seats(mover), x.float()); R[a:a + 4096, t - T0] = out.cpu().numpy()
        if a % (4096 * 10) == 0: print(a, n, round(time.time() - t0), 's', flush=True)
    np.save(W + '/readings.npy', R); print('read', R.shape, 'done', round(time.time() - t0), 's')
def body(m, planes, hands, seat):
    """only the margins of a ResNet3 (no policy head): much cheaper"""
    from model import hand_vector
    x = m.stem(planes) + m.hands(torch.cat([hand_vector(hands), F.one_hot(seat, 4).to(planes.dtype)], 1)).view(len(planes), -1, 1, 1); x = m.blocks(x)
    return m.value(F.gelu(m.glob(torch.cat([x.mean((2, 3)), x.amax((2, 3))], 1))))[:, :4]

class Games:
    def __init__(s):
        z = np.load('tmp/m13/games.npz'); s.moves = torch.tensor(z['moves'], device=dev); sc = torch.tensor(z['scores'].astype(np.float32), device=dev); s.final = (sc - (sc.sum(1, keepdim=True) - sc) / 3) / 20
        R = torch.tensor(np.load(W + '/readings.npy'), device=dev).float(); L = torch.zeros(len(R), TR - T0 + 1, 4, device=dev)
        for t in range(T0, TR + 1):
            j = torch.arange(1, (T1 - t) // 4 + 1, device=dev); w = 0.7 ** (j - 1).float(); L[:, t - T0] = (R[:, t - T0 + 4 * j] * (w / w.sum()).view(1, -1, 1)).sum(1)
        s.R, s.later = R, L; dig = z['seed'] % 10; s.train = torch.tensor(np.where(dig != 8)[0], device=dev); s.val = torch.tensor(np.where(dig == 8)[0], device=dev)
def batch(D, G, g, t):
    mv = G.moves[g].long(); mover = t % 4; p, h = D.encode(*D.boards(mv, t), mover); r = rel_seats(mover); return p, h, mover, G.later[g, t - T0].gather(1, r), G.final[g].gather(1, r), G.R[g, t - T0].gather(1, r)

def train(a):
    D, G = Data(), Games(); base = today().to(memory_format=torch.channels_last); m = V6(a.width, a.blocks).to(dev)
    if (a.width, a.blocks) == (96, 8): m.net.load_state_dict(base.state_dict()); m.later[0].weight.data.copy_(base.value[0].weight); m.later[0].bias.data.copy_(base.value[0].bias); m.later[2].weight.data.copy_(base.value[2].weight[:4]); m.later[2].bias.data.copy_(base.value[2].bias[:4])
    m = m.to(memory_format=torch.channels_last); sh = V6(a.width, a.blocks).to(dev); opt = torch.optim.AdamW(m.parameters(), lr=a.lr, weight_decay=0.01); ema = EMA(m, 0.999); rng = torch.Generator(dev).manual_seed(a.seed); t0 = time.time(); hist = []
    vg = G.val[torch.randint(len(G.val), (40960,), generator=torch.Generator(dev).manual_seed(0), device=dev)]; vt = torch.randint(T0, TR + 1, (40960,), generator=torch.Generator(dev).manual_seed(1), device=dev)
    def evaluate(x, own=False):
        x.eval(); s = torch.zeros(6, device=dev, dtype=torch.float64); L, Fi = [], []
        with torch.no_grad():
            for i in range(0, len(vg), 1024):
                p, h, mover, later, fin, now = batch(D, G, vg[i:i + 1024], vt[i:i + 1024])
                with torch.autocast('cuda', torch.bfloat16): o = x(p.to(memory_format=torch.channels_last), h, mover)
                ol = o['margins'] if own else o['later']; L.append(torch.stack([later[:, 3], ol[:, 3].float()])); Fi.append(torch.stack([fin[:, 3], o['margins'][:, 3].float()]))
        L, Fi = torch.cat(L, 1), torch.cat(Fi, 1); r2 = lambda v: float(1 - ((v[0] - v[1]) ** 2).mean() / v[0].var()); return dict(later=r2(L), final=r2(Fi), final_by_later=r2(torch.stack([Fi[0], L[1]])))
    print('today', evaluate(base, True), flush=True); best = (-9, None)
    for step in range(a.steps):
        for q in opt.param_groups: q['lr'] = a.lr * cosine(step, a.steps, warmup=300)
        g = G.train[torch.randint(len(G.train), (a.batch,), generator=rng, device=dev)]; t = torch.randint(T0, TR + 1, (a.batch,), generator=rng, device=dev); p, h, mover, later, fin, _ = batch(D, G, g, t); p = p.to(memory_format=torch.channels_last)
        with torch.no_grad(), torch.autocast('cuda', torch.bfloat16): q = base(p, h, mover)['policy'][:, 1].float()
        with torch.autocast('cuda', torch.bfloat16): o = m(p, h, mover)
        mask = legal_mask(D.t, p.contiguous(), h); none = ~mask.any(1); mask[none] = True
        lt = F.log_softmax(q.masked_fill(~mask, -1e9), 1); ls = F.log_softmax(o['policy'][:, 1].float().masked_fill(~mask, -1e9), 1); kl = ((lt.exp() * (lt - ls)).sum(1) * ~none).mean()
        ml, mf = F.mse_loss(o['later'], later), F.mse_loss(o['margins'].float(), fin); loss = a.wl * ml + mf + kl
        opt.zero_grad(set_to_none=True); loss.backward(); nn.utils.clip_grad_norm_(m.parameters(), 1.0); opt.step(); ema.update(m)
        if (step + 1) % 200 == 0: print(f'step {step + 1} later {ml.item():.4f} final {mf.item():.4f} kl {kl.item():.4f} | {(time.time() - t0) / (step + 1) * 1000:.0f} ms/step', flush=True)
        if (step + 1) % a.every == 0 or step + 1 == a.steps:
            sh.load_state_dict(ema.state); v = evaluate(sh); hist.append((step + 1, v)); print(f'EVAL {step + 1}', v, f'{time.time() - t0:.0f} s', flush=True); score = v['later'] + v['final']
            if score > best[0]: best = (score, step + 1); torch.save(dict(width=a.width, blocks=a.blocks, state={k: x.clone() for k, x in sh.state_dict().items()}, step=step + 1, val=v, args=vars(a)), f'{W}/{a.name}.pt')
    json.dump(hist, open(f'{W}/{a.name}.json', 'w')); print('best step', best[1], flush=True)
def load(name):
    ck = torch.load(f'{W}/{name}.pt', map_location=dev, weights_only=False); m = V6(ck['width'], ck['blocks']).to(dev); m.load_state_dict(ck['state']); return m.eval(), ck

@torch.no_grad()
def pairs(a):
    """held-out pairs, reading right after the move: how well does each output, or a mix, order the two moves?"""
    D = Data(); z = np.load('tmp/m13/pairs.npz'); d, sd = z['d'], z['seed']; ply = torch.tensor(z['ply'], device=dev); st = torch.tensor(z['seat'], device=dev); base = today(); m, ck = load(a.name); V = []
    for k in 'ab':
        mv = torch.tensor(z['prefix'].astype(np.int64), device=dev); mv[torch.arange(len(mv)), ply] = torch.tensor(z[k].astype(np.int64), device=dev); out = []
        for i in range(0, len(mv), 512):
            s = slice(i, i + 512); mover = (ply[s] + 1) % 4; p, h = D.encode(*D.boards(mv[s], ply[s] + 1), mover); o = m(p, h, mover); out.append(torch.stack([base(p, h, mover)['margins'][:, 3], o['margins'][:, 3], o['later'][:, 3]], 1) * 20)
        V.append(torch.cat(out).cpu().numpy())
    X = V[1] - V[0]; rng = np.random.default_rng(0); u, inv = np.unique(sd, return_inverse=True); K = rng.integers(0, len(u), (2000, len(u))); n = np.bincount(inv, minlength=len(u))
    def show(nm, x):
        y = np.sign(x) * d; b = np.bincount(inv, y, len(u)); q = b[K].sum(1) / n[K].sum(1); print(f'  {nm:24s} corr {np.corrcoef(x, d)[0, 1]:+.3f}  points {y.mean():+.2f} [{np.percentile(q, 2.5):+.2f}, {np.percentile(q, 97.5):+.2f}]'); return y.mean()
    print(a.name, 'step', ck['step'], ck['val'], len(d), 'pairs'); show("today's margin", X[:, 0]); r = {w: show(f'later x {w} + final x {1 - w:.2f}', w * X[:, 2] + (1 - w) * X[:, 1]) for w in (0, .25, .5, .75, 1)}
    print('  spread of the difference (points):', X.std(0).round(2)); json.dump(r, open(f'{W}/{a.name}.pairs.json', 'w'))

@torch.no_grad()
def look(a):
    """held-out pairs with the engine's whole second look: the margin after the move and the mean margin one round later (3 sampled lines, replies by the
    policy head plus noise, the same luck for both moves), averaged. `today`: today's network does both; otherwise the named network does both."""
    D = Data(); z = np.load('tmp/m13/pairs.npz'); d, sd = z['d'], z['seed']; ply = torch.tensor(z['ply'], device=dev); st = ply % 4; n = len(d); NL, B = a.lines, max(8, 384 // a.lines)
    pol = torch.tensor(D.pi.policy, device=dev); piece, NP = D.piece[:-1], D.none; m = None if a.name == 'today' else load(a.name)[0]; base = today() if m is None else None
    def run(p, h, mover):
        if m is None: o = base(p, h, mover); return o['policy'][:, 1].float(), torch.stack([o['margins'], o['margins']], -1) * 20
        o = m(p, h, mover); return o['policy'][:, 1].float(), torch.stack([o['margins'].float(), o['later']], -1) * 20
    J = [1] + [1 + 3 + 4 * x for x in range(a.rounds)]; V = np.zeros((n, 2, len(J), 2)); gen = torch.Generator(dev).manual_seed(7); t0 = time.time()  # pair, move, (now, a round later), (final, later)
    for i in range(0, n, B):
        k = torch.arange(i, min(i + B, n), device=dev); b = len(k); mv = torch.tensor(z['prefix'][i:i + B].astype(np.int64), device=dev).repeat_interleave(2, 0); q = ply[k].repeat_interleave(2); me = st[k].repeat_interleave(2)
        mv[torch.arange(2 * b), q] = torch.tensor(np.stack([z['a'][i:i + B], z['b'][i:i + B]], 1).astype(np.int64), device=dev).view(-1); r = torch.arange(2 * b * NL, device=dev)
        mv, q, me = mv.repeat_interleave(NL, 0), q.repeat_interleave(NL), me.repeat_interleave(NL)
        for j in range(1, J[-1] + 1):
            t = q + j; mover = t % 4; p, h = D.encode(*D.boards(mv, t), mover); logit, val = run(p, h, mover)
            if j in J: V[i:i + b, :, J.index(j)] = val[r, (me - mover) % 4].view(b, 2, NL, 2).mean(2).cpu().numpy()
            if j == J[-1]: break
            mask = legal_mask(D.t, p.contiguous(), h); lp = F.log_softmax(logit.masked_fill(~mask, -1e9), 1); luck = -torch.log(-torch.log(torch.rand(b, 1, NL, NP, device=dev, generator=gen).clamp(1e-9, 1 - 1e-7))).expand(b, 2, NL, NP).reshape(-1, NP)
            x = lp.gather(1, pol[mover]); ok = mask.gather(1, pol[mover]); c = (x + luck).masked_fill(~ok, -1e9).argmax(1); mv[r, t] = torch.where(ok.any(1), c, -1)
        if i % (B * 10) == 0: print(i, n, round(time.time() - t0), 's', flush=True)
        if a.limit and time.time() - t0 > a.limit: n = i + b; break
    V, d, sd = V[:n], d[:n], sd[:n]; X = V[:, 1] - V[:, 0]; rng = np.random.default_rng(0); u, inv = np.unique(sd, return_inverse=True); K = rng.integers(0, len(u), (2000, len(u))); c = np.bincount(inv, minlength=len(u)); np.savez(f'{W}/{a.name}.look{a.lines}x{a.rounds}.npz', V=V, d=d, seed=sd)
    print(a.name, n, 'pairs')
    for w in (0, .25, .5, .75, 1):
        s = w * X[:, :, 1] + (1 - w) * X[:, :, 0]; line = f'  later x {w}:'
        for nm, x in [('after the move', s[:, 0])] + [(f'{x} later', s[:, x]) for x in range(1, len(J))] + [('mean of all', s.mean(1))]: y = np.sign(x) * d; g = np.bincount(inv, y, len(u))[K].sum(1) / c[K].sum(1); line += f' {nm} {y.mean():+.2f} [{np.percentile(g, 2.5):+.2f}, {np.percentile(g, 97.5):+.2f}] corr {np.corrcoef(x, d)[0, 1]:+.3f} |'
        print(line); 
        if m is None: break

@torch.no_grad()
def improve(a):
    """Labels for the move list: positions of the stored training games at turns 4 to 8 (plies 12 to 31, any seat). The named network plays the engine's second look
    there (16 listed, 6 looked at, 3 lines, margins as the engine reads them) and the policy target is softmax(score) over the 16 moves: 0.5 x (margin now + a round
    later) + log-preference for the six, margin now + log-preference for the other ten. Writes shards until `--stop`."""
    D = Data(); z = np.load('tmp/m13/games.npz'); M = torch.tensor(z['moves'].astype(np.int64)); ok = np.where(z['seed'] % 10 != 8)[0]; m, _ = load(a.name); m = m.to(memory_format=torch.channels_last); pol = torch.tensor(D.pi.policy, device=dev); board = torch.tensor(D.pi.board, device=dev)
    rng = np.random.default_rng(a.seed + 77); gen = torch.Generator(dev).manual_seed(a.seed + 77); os.makedirs(W + '/improve', exist_ok=True); B, L, K, NL, NP = 192, 16, 6, 3, D.none; t0 = time.time(); shard = len(os.listdir(W + '/improve')); rng = np.random.default_rng(a.seed + 77 + shard); buf = []; count = 0
    def run(p, h, mover, want=True):
        with torch.autocast('cuda', torch.float16): o = m(p.to(memory_format=torch.channels_last), h, mover)
        mg = (a.mix * o['later'].float() + (1 - a.mix) * o['margins'].float()) * 20; mask = legal_mask(D.t, p.contiguous(), h) if want else None
        return (F.log_softmax(o['policy'][:, 1].float().masked_fill(~mask, -1e9), 1) if want else None), mask, mg
    while time.time() < a.stop:
        g = rng.choice(ok, B); t = torch.tensor(rng.integers(12, 32, B), device=dev); mv = M[g].to(dev); me = t % 4; p, h = D.encode(*D.boards(mv, t), me); lp, mask, _ = run(p, h, me); enough = mask.sum(1) >= L
        mv, t, me, lp, g = mv[enough], t[enough], me[enough], lp[enough], torch.tensor(g, device=dev)[enough]; b = len(t); top, slot = lp.topk(L, 1); cand = board[me].gather(1, slot)
        x = mv.repeat_interleave(L, 0); tt = t.repeat_interleave(L); x[torch.arange(b * L, device=dev), tt] = cand.view(-1); mm = (tt + 1) % 4; p, h = D.encode(*D.boards(x, tt + 1), mm); lp2, mask2, mg = run(p, h, mm); now = mg[:, 3].view(b, L); value = now + top
        rest = value.clone(); rest[:, 0] = 1e9; keep = rest.topk(K, 1).indices; f = (torch.arange(b, device=dev)[:, None] * L + keep).view(-1).repeat_interleave(NL); y = x[f]; ty = tt[f]; lpy, mky = lp2[f], mask2[f]
        for j in (1, 2, 3):
            mover = (ty + j) % 4; luck = -torch.log(-torch.log(torch.rand(b, 1, NL, NP, device=dev, generator=gen).clamp(1e-9, 1 - 1e-7))).expand(b, K, NL, NP).reshape(-1, NP); can = mky.gather(1, pol[mover]); c = (lpy.gather(1, pol[mover]) + luck).masked_fill(~can, -1e9).argmax(1)
            y[torch.arange(len(y), device=dev), ty + j] = torch.where(can.any(1), c, -1); nx = (ty + j + 1) % 4; p, h = D.encode(*D.boards(y, ty + j + 1), nx); lpy, mky, mg = run(p, h, nx, j < 3)
        later = mg[:, 0].view(b, K, NL).mean(2); score = value.clone(); score.scatter_(1, keep, .5 * (now.gather(1, keep) + later) + top.gather(1, keep)); q = F.softmax(score, 1)
        buf.append((g.int().cpu().numpy(), t.char().cpu().numpy(), slot.int().cpu().numpy(), q.half().cpu().numpy(), top.logsumexp(1).exp().half().cpu().numpy(), (score.argmax(1) == 0).cpu().numpy())); count += b
        if len(buf) == 250 or time.time() >= a.stop:
            np.savez(f'{W}/improve/{shard:04d}.npz', **{k: np.concatenate(v) for k, v in zip(('game', 'ply', 'slot', 'q', 'inside', 'kept'), zip(*buf))}); print(f'shard {shard}: {count} positions, {count / (time.time() - t0):.0f} a second, first choice kept {np.concatenate([v[5] for v in buf]).mean():.2f}', flush=True); shard += 1; buf = []
    print('DONE improve', count, flush=True)

class Export(nn.Module):
    def __init__(s, m, w): super().__init__(); s.m, s.w = m, w
    def forward(s, planes, hands, seat):
        from model import utility_probabilities
        o = s.m(planes, hands, seat); p = o['policy'].float(); return p[:, 0], p[:, 1], utility_probabilities(o['utility'].float()).reshape(-1, 12), (s.w * o['later'] + (1 - s.w) * o['margins'].float()) * 20.0, o['search'].float()
def export(a):
    m, _ = load(a.name); e = Export(m.cpu(), a.mix).eval(); names = ['policy', 'teacher', 'utilities', 'margins', 'search']; f = f'{W}/{a.name}-w{a.mix}.fp32.onnx'
    torch.onnx.export(e, (torch.zeros(2, 13, 20, 20), torch.zeros(2, 4, 21), torch.zeros(2, dtype=torch.int64)), f, input_names=['planes', 'hands', 'seat'], output_names=names, opset_version=17, dynamo=False, dynamic_axes={k: {0: 'batch'} for k in ['planes', 'hands', 'seat'] + names}); print(f, os.path.getsize(f))

if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('what'); p.add_argument('--name', default='v6a'); p.add_argument('--steps', type=int, default=30000); p.add_argument('--batch', type=int, default=1024); p.add_argument('--lr', type=float, default=5e-4); p.add_argument('--every', type=int, default=2500)
    p.add_argument('--wl', type=float, default=5.0); p.add_argument('--width', type=int, default=96); p.add_argument('--blocks', type=int, default=8); p.add_argument('--seed', type=int, default=0); p.add_argument('--mix', type=float, default=0.5); p.add_argument('--limit', type=float, default=0); p.add_argument('--stop', type=float, default=0); p.add_argument('--lines', type=int, default=3); p.add_argument('--rounds', type=int, default=1); a = p.parse_args(); os.makedirs(W, exist_ok=True)
    read() if a.what == 'read' else {'train': train, 'pairs': pairs, 'look': look, 'improve': improve, 'export': export}[a.what](a)
