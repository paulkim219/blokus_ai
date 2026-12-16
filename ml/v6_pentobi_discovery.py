"""v6 protocol 9 stage A: can real Pentobi opponents be identified from their moves? (docs/V6_OPPONENT_REPLAY.md)

    python3 ml/v6_pentobi_discovery.py em <dump> <out-dir> <restart>...   # unlabelled EM restarts -> em-r<r>.npz
    python3 ml/v6_pentobi_discovery.py fixed <dump> <out-dir>             # pooled, seat-position, labelled -> fixed.npz
    python3 ml/v6_pentobi_discovery.py evaluate <dump> <out-dir>          # held-out read-out -> readout.json

<dump> is the n11_features dump of the four ladder files in FILES order. A seed is held out if seed mod 3 = 2
(all rotations, all seats); every model is fitted on the other seeds. Models are 6-band n11 logits (L2 1e-3 on
columns standardised per band on the training decisions); features are held as float32, scores and softmax in
float64. The unlabelled fit is protocol 8's EM over seat-games with estimated mixing weights.
"""
import argparse
import csv
import glob
import itertools
import json
import os
import random
import sys

import numpy as np
from scipy.optimize import minimize

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n11_fit_prior import BANDS6, Dump  # noqa: E402
from p4_fit_prior import segment_softmax_stats  # noqa: E402

FILES = ["L5-vs-L6", "L6-vs-L5", "L6-vs-L7", "L7-vs-L6"]
SEED_PREFIX = [9745, 9740, 9755, 9750]  # seed // 10_000 of each file, checked on load
COLORS = ["blue", "green", "purple", "yellow"]  # engine SEAT_COLORS order
LEVELS = [5, 6, 7]
K = 3
L2 = 1e-3
CHECKPOINTS = [3, 5, 8, 12]
BANDS = list(zip(BANDS6[:-1], BANDS6[1:]))


class Data:
    """Decision metadata of the dump: seat-game unit, level, seat, split."""

    def __init__(self, prefix):
        self.dump = Dump(prefix)
        recs = list(csv.DictReader(open(prefix + ".csv")))
        self.file = np.array([int(r["file"]) for r in recs])
        self.seed = np.array([int(r["seed"]) for r in recs])
        for f, p in enumerate(SEED_PREFIX):
            assert (self.seed[self.file == f] // 10_000 == p).all(), f"file {f} is not {FILES[f]}"
        self.seat = np.array([int(r["seat"]) for r in recs])
        self.ply = np.array([int(r["ply"]) for r in recs])
        lone = np.array([COLORS.index(r["lone"]) for r in recs])
        challenger = np.array([int(FILES[f].split("-vs-")[0][1:]) for f in self.file])
        champion = np.array([int(FILES[f].split("-vs-")[1][1:]) for f in self.file])
        self.level = np.where(self.seat == lone, challenger, champion)
        self.own = self.dump.own
        self.test = self.seed % 3 == 2
        keys = [(int(f), int(s), int(lo), int(st)) for f, s, lo, st in zip(self.file, self.seed, lone, self.seat)]
        self.units = sorted(set(keys))
        index = {u: i for i, u in enumerate(self.units)}
        self.unit = np.array([index[k] for k in keys])
        self.unit_level = np.zeros(len(self.units), int)
        self.unit_level[self.unit] = self.level
        self.unit_test = np.zeros(len(self.units), bool)
        self.unit_test[self.unit] = self.test


class Band:
    """Training decisions of one own-move band, standardised, float32."""

    def __init__(self, data, mask):
        self.idx = np.nonzero(mask)[0]
        b = data.dump.block(mask)
        X = b.X
        mu, sd = X.mean(0), X.std(0)
        sd[sd < 1e-9] = 1.0
        self.sd = sd
        self.Z = ((X - mu) / sd).astype(np.float32)
        del b.X, X
        self.starts, self.counts, self.label_rows = b.starts, b.counts, b.label_rows
        self.Zl = self.Z[self.label_rows].astype(np.float64)
        self.row_decision = np.repeat(np.arange(len(self.idx)), self.counts)

    def scores(self, w):
        return (self.Z @ w.astype(np.float32)).astype(np.float64)

    def loglik(self, w):
        s = self.scores(w)
        lse, _ = segment_softmax_stats(s, self.starts, self.counts)
        return s[self.label_rows] - lse

    def fit(self, weights, w0):
        W = weights.sum()
        if W <= 0:
            return w0
        row_w = weights[self.row_decision]

        def f(w):
            s = self.scores(w)
            lse, p = segment_softmax_stats(s, self.starts, self.counts)
            nll = (weights @ (lse - s[self.label_rows])) / W + 0.5 * L2 * w @ w
            g = ((self.Z.T @ (p * row_w).astype(np.float32)).astype(np.float64) - self.Zl.T @ weights) / W + L2 * w
            return nll, g

        return minimize(f, w0, jac=True, method="L-BFGS-B", options={"maxiter": 1000}).x


def train_bands(data):
    return [Band(data, ~data.test & (data.own >= lo) & (data.own < hi)) for lo, hi in BANDS]


def raw(bands, w):
    """Weights on unstandardised features (the mean shift is constant within a decision)."""
    return np.stack([wb / b.sd for wb, b in zip(w, bands)])


def cmd_em(dump, out, restarts):
    data = Data(dump)
    bands = train_bands(data)
    train_units = np.nonzero(~data.unit_test)[0]
    local = {u: i for i, u in enumerate(train_units)}
    for b in bands:
        b.unit = np.array([local[u] for u in data.unit[b.idx]])
    n_units, decisions = len(train_units), sum(len(b.idx) for b in bands)
    for r in restarts:
        rng = np.random.default_rng(r)
        R = rng.dirichlet(np.ones(K), size=n_units)
        w = [[np.zeros(b.Z.shape[1]) for b in bands] for _ in range(K)]
        history = []
        for it in range(60):
            for k in range(K):
                w[k] = [b.fit(R[b.unit, k], w0) for b, w0 in zip(bands, w[k])]
            pi = R.mean(0)
            U = np.zeros((n_units, K))
            for bi, b in enumerate(bands):
                for k in range(K):
                    np.add.at(U[:, k], b.unit, b.loglik(w[k][bi]))
            U += np.log(pi)
            m = U.max(1, keepdims=True)
            lse = np.log(np.exp(U - m).sum(1)) + m[:, 0]
            ll = float(lse.sum() / decisions)
            history.append(ll)
            R = np.exp(U - lse[:, None])
            print(f"restart {r} iteration {it + 1}: {ll:.6f} weights {np.round(pi, 3).tolist()}", flush=True)
            if it > 0 and ll - history[-2] < 1e-5:
                break
        np.savez(os.path.join(out, f"em-r{r}.npz"), weights=np.stack([raw(bands, w[k]) for k in range(K)]),
                 pi=R.mean(0), history=np.array(history), R=R, units=train_units)


def cmd_fixed(dump, out):
    data = Data(dump)
    bands = train_bands(data)
    models = {}
    groups = {"P": lambda d: np.ones(len(d.seat))}
    for c in range(4):
        groups[f"S{c}"] = lambda d, c=c: (d.seat == c).astype(float)
    for lv in LEVELS:
        groups[f"L{lv}"] = lambda d, lv=lv: (d.level == lv).astype(float)
    for name, g in groups.items():
        weights = g(data)
        w = [b.fit(weights[b.idx], np.zeros(b.Z.shape[1])) for b in bands]
        models[name] = raw(bands, w)
        print(f"fixed {name} done", flush=True)
    shares = np.array([np.mean(data.unit_level[~data.unit_test] == lv) for lv in LEVELS])
    np.savez(os.path.join(out, "fixed.npz"), level_shares=shares, **models)


def test_loglik(data, models):
    """{name: per-decision log-likelihood on test decisions (NaN elsewhere)} for raw-weight models [bands, F]."""
    out = {name: np.full(len(data.seed), np.nan) for name in models}
    for bi, (lo, hi) in enumerate(BANDS):
        mask = data.test & (data.own >= lo) & (data.own < hi)
        idx = np.nonzero(mask)[0]
        b = data.dump.block(mask)
        for name, W in models.items():
            s = b.X @ W[bi]
            lse, _ = segment_softmax_stats(s, b.starts, b.counts)
            out[name][idx] = s[b.label_rows] - lse
    return out


def boot(per_seed):
    seeds = sorted(per_seed)
    x = [per_seed[s] for s in seeds]
    rng = random.Random(611)
    b = sorted(float(np.mean(rng.choices(x, k=len(x)))) for _ in range(2000))
    return {"mean": float(np.mean(x)), "ci95": [b[49], b[1949]], "test_seeds": len(x)}


def agreement(truth, hard):
    return max(float(np.mean(truth == np.array(p)[hard])) for p in itertools.permutations(range(K)))


def mixture_predict(post_log, ll):
    """log Σ_k post_k p_k for normalised log-posterior rows post_log [n, K] and ll [n, K]."""
    a = post_log + ll
    m = a.max(1, keepdims=True)
    return np.log(np.exp(a - m).sum(1)) + m[:, 0]


def normalise(a):
    m = a.max(-1, keepdims=True)
    return a - (np.log(np.exp(a - m).sum(-1, keepdims=True)) + m)


def cmd_evaluate(dump, out):
    data = Data(dump)
    runs = sorted(glob.glob(os.path.join(out, "em-r*.npz")), key=lambda p: int(p.split("-r")[-1][:-4]))
    ems = [dict(np.load(p)) for p in runs]
    finals = [float(e["history"][-1]) for e in ems]
    sel = int(np.argmax(finals))
    em = ems[sel]
    fx = dict(np.load(os.path.join(out, "fixed.npz")))
    models = {n: fx[n] for n in ["P", "S0", "S1", "S2", "S3", "L5", "L6", "L7"]}
    for k in range(K):
        models[f"U{k}"] = em["weights"][k]
    ll = test_loglik(data, models)
    logpi = np.log(em["pi"])
    loglv = np.log(fx["level_shares"])

    # Test seat-games: decision indices in game order (the dump is in ply order within a game).
    games = {}
    for i in np.nonzero(data.test)[0]:
        f, s, lo, st = data.units[data.unit[i]]
        games.setdefault((f, s, lo), {}).setdefault(st, []).append(i)
    Uall = np.stack([ll[f"U{k}"] for k in range(K)], 1)
    Lall = np.stack([ll[f"L{lv}"] for lv in LEVELS], 1)
    arms = ["P", "S", "oracle", "labelled_history", "unlabelled_population", "unlabelled_history", "unlabelled_wrong_seat"]
    per = {n: {a: {} for a in arms} for n in CHECKPOINTS}  # checkpoint -> arm -> seed -> list of values
    for (f, s, lo), seats in games.items():
        for st, idx in seats.items():
            idx = np.array(sorted(idx, key=lambda i: data.ply[i]))
            other = np.array(sorted(seats.get((st + 1) % 4, []), key=lambda i: data.ply[i]), dtype=int)
            for n in CHECKPOINTS:
                if len(idx) <= n or len(other) < n:
                    continue
                later = idx[n:]
                post_u = normalise(logpi + Uall[idx[:n]].sum(0))
                post_w = normalise(logpi + Uall[other[:n]].sum(0))
                post_l = normalise(loglv + Lall[idx[:n]].sum(0))
                lv = data.level[idx[0]]
                vals = {
                    "P": ll["P"][later],
                    "S": ll[f"S{st}"][later],
                    "oracle": ll[f"L{lv}"][later],
                    "labelled_history": mixture_predict(np.broadcast_to(post_l, (len(later), K)), Lall[later]),
                    "unlabelled_population": mixture_predict(np.broadcast_to(normalise(logpi), (len(later), K)), Uall[later]),
                    "unlabelled_history": mixture_predict(np.broadcast_to(post_u, (len(later), K)), Uall[later]),
                    "unlabelled_wrong_seat": mixture_predict(np.broadcast_to(post_w, (len(later), K)), Uall[later]),
                }
                for a, v in vals.items():
                    per[n][a].setdefault(s, []).extend(v.tolist())
    assert all(np.isfinite(v).all() for d in per.values() for a in d.values() for v in a.values())

    def diff(a, b, checkpoints=CHECKPOINTS):
        by_seed = {}
        for n in checkpoints:
            for s in per[n][a]:
                by_seed.setdefault(s, []).append(np.mean(per[n][a][s]) - np.mean(per[n][b][s]))
        return boot({s: float(np.mean(v)) for s, v in by_seed.items()})

    comps = {
        "primary_unlabelled_history_minus_pooled": ("unlabelled_history", "P"),
        "control_unlabelled_history_minus_wrong_seat": ("unlabelled_history", "unlabelled_wrong_seat"),
        "control_unlabelled_history_minus_seat_position": ("unlabelled_history", "S"),
        "unlabelled_history_minus_unlabelled_population": ("unlabelled_history", "unlabelled_population"),
        "labelled_history_minus_pooled": ("labelled_history", "P"),
        "labelled_oracle_minus_pooled": ("oracle", "P"),
        "unlabelled_history_minus_labelled_history": ("unlabelled_history", "labelled_history"),
        "seat_position_minus_pooled": ("S", "P"),
        "unlabelled_population_minus_pooled": ("unlabelled_population", "P"),
    }
    res = {"selected_restart": sel, "mixing_weights": em["pi"].tolist(), "comparisons": {}, "by_checkpoint": {}}
    for name, (a, b) in comps.items():
        res["comparisons"][name] = diff(a, b)
        res["by_checkpoint"][name] = {n: diff(a, b, [n]) for n in CHECKPOINTS}
    res["scored_decisions_by_checkpoint"] = {n: sum(len(v) for v in per[n]["P"].values()) for n in CHECKPOINTS}
    res["mean_loglik_by_checkpoint"] = {n: {a: float(np.mean([x for v in per[n][a].values() for x in v])) for a in arms}
                                        for n in CHECKPOINTS}
    p = res["comparisons"]["primary_unlabelled_history_minus_pooled"]
    lows = [res["comparisons"][c]["ci95"][0] for c in ["primary_unlabelled_history_minus_pooled",
                                                         "control_unlabelled_history_minus_wrong_seat",
                                                         "control_unlabelled_history_minus_seat_position"]]
    res["decision"] = ("fail" if min(lows) <= 0 else "pass" if p["mean"] >= 0.010 else "detectable but small")

    # Agreement with levels and component composition.
    train_units = em["units"]
    hard_train = em["R"].argmax(1)
    lv_train = np.array([LEVELS.index(x) for x in data.unit_level[train_units]])
    test_units = np.nonzero(data.unit_test)[0]
    Ut = np.zeros((len(data.units), K))
    tmask = data.test
    for k in range(K):
        np.add.at(Ut[:, k], data.unit[tmask], ll[f"U{k}"][tmask])
    hard_test = (Ut[test_units] + logpi).argmax(1)
    lv_test = np.array([LEVELS.index(x) for x in data.unit_level[test_units]])
    seat_train = np.array([data.units[u][3] for u in train_units])
    res["agreement_with_level"] = {"train": agreement(lv_train, hard_train), "test": agreement(lv_test, hard_test),
                                   "majority_level_baseline_train": float(np.max(np.bincount(lv_train)) / len(lv_train))}
    res["agreement_with_seat_colour_train"] = max(
        float(np.mean(seat_train == np.array(q)[hard_train])) for q in itertools.permutations(range(4), K))
    res["components"] = [{"weight": float(em["pi"][k]),
                          "train_level_shares": {str(lv): float(np.mean(lv_train[hard_train == k] == i)) for i, lv in enumerate(LEVELS)},
                          "train_seat_shares": {COLORS[c]: float(np.mean(seat_train[hard_train == k] == c)) for c in range(4)},
                          "train_seat_games": int(np.sum(hard_train == k))} for k in range(K)]
    hs = [em_["R"].argmax(1) for em_ in ems]
    res["restarts"] = [{"restart": int(path.split("-r")[-1][:-4]), "final_loglik": float(e["history"][-1]),
                        "iterations": len(e["history"]),
                        "likelihood_drops": [float(b - a) for a, b in zip(e["history"], e["history"][1:]) if b - a < -1e-9],
                        "agreement_with_selected": agreement(hs[sel], h), "agreement_with_level": agreement(lv_train, h),
                        "mixing_weights": e["pi"].tolist()} for path, e, h in zip(runs, ems, hs)]
    print(json.dumps(res, indent=1))
    json.dump(res, open(os.path.join(out, "readout.json"), "w"), indent=1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["em", "fixed", "evaluate"])
    ap.add_argument("dump")
    ap.add_argument("out")
    ap.add_argument("restarts", nargs="*", type=int)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    {"em": lambda: cmd_em(a.dump, a.out, a.restarts), "fixed": lambda: cmd_fixed(a.dump, a.out),
     "evaluate": lambda: cmd_evaluate(a.dump, a.out)}[a.cmd]()
