"""v6 protocol 8: discover the held-out family from unlabelled games by EM (docs/V6_OPPONENT_REPLAY.md).

    python3 ml/v6_fit_unlabelled_family.py merge <sample-dir>
        writes <sample-dir>/all.moves.jsonl (every opponent seat marked "pentobi") and labels.json
        (seat-game -> true policy index, used only for reporting); then dump it with examples/n11_features.rs
        to <sample-dir>/fall
    python3 ml/v6_fit_unlabelled_family.py fit <sample-dir> <out.json> [--restarts 8] [--max-iter 60]

A mixture of three 6-band n11 logits with one latent type per seat-game (game seed, seat) and fixed
mixing weights 1/3. E-step: responsibilities proportional to the product of the seat-game's chosen-move
probabilities. M-step: per component and band, the logit refitted with every decision weighted by its
seat-game's responsibility (L2 1e-3 on columns standardised once per band, L-BFGS warm-started). Stops when
the mean training log-likelihood per decision improves by less than 1e-5, or after --max-iter iterations.
Restart r draws Dirichlet(1, 1, 1) responsibilities with numpy default_rng(r). The restart with the highest
final training log-likelihood is written (components ordered by descending total responsibility); no label
is consulted for fitting, selection or order. <out.json>.meta.json reports every restart; <out>.low.json is
the lowest-likelihood restart.
"""
import argparse
import csv
import itertools
import json
import os
import sys
from collections import defaultdict

import numpy as np
from scipy.optimize import minimize

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n11_fit_prior import BANDS6, FEATURES, Dump  # noqa: E402
from p4_fit_prior import segment_softmax_stats  # noqa: E402

L2 = 1e-3
K = 3


def merge(sample):
    games = {}
    labels = {}
    for k in range(K):
        for line in open(os.path.join(sample, f"policy-{k}.moves.jsonl")):
            g = json.loads(line)
            seats = [s for s, e in enumerate(g["engines"]) if e == "pentobi"]
            rec = games.setdefault(g["seed"], dict(g, engines=["other"] * 4))
            assert rec["moves"] == g["moves"]
            for s in seats:
                rec["engines"][s] = "pentobi"
                labels[f"{g['seed']}:{s}"] = k
    with open(os.path.join(sample, "all.moves.jsonl"), "w") as f:
        for seed in sorted(games):
            f.write(json.dumps(games[seed]) + "\n")
    json.dump(labels, open(os.path.join(sample, "labels.json"), "w"))
    print(f"{len(games)} games, {len(labels)} opponent seat-games")


class Band:
    def __init__(self, dump, mask, unit_of_decision):
        idx = np.nonzero(mask)[0]
        b = dump.block(mask)
        mu, sd = b.X.mean(0), b.X.std(0)
        sd[sd < 1e-9] = 1.0
        self.sd = sd
        self.Z = (b.X - mu) / sd
        del b.X
        self.starts, self.counts, self.label_rows = b.starts, b.counts, b.label_rows
        self.unit = unit_of_decision[idx]
        self.decisions = len(idx)
        self.row_decision = np.repeat(np.arange(self.decisions), self.counts)

    def loglik(self, w):
        s = self.Z @ w
        lse, _ = segment_softmax_stats(s, self.starts, self.counts)
        return s[self.label_rows] - lse

    def fit(self, weights, w0):
        """Weighted multinomial logit; weights per decision."""
        W = weights.sum()
        if W <= 0:
            return w0
        row_w = weights[self.row_decision]
        Zl = self.Z[self.label_rows]

        def f(w):
            s = self.Z @ w
            lse, p = segment_softmax_stats(s, self.starts, self.counts)
            nll = (weights @ (lse - s[self.label_rows])) / W + 0.5 * L2 * w @ w
            g = (self.Z.T @ (p * row_w) - Zl.T @ weights) / W + L2 * w
            return nll, g

        return minimize(f, w0, jac=True, method="L-BFGS-B", options={"maxiter": 1000}).x


def load(sample):
    d = Dump(os.path.join(sample, "fall"))
    recs = list(csv.DictReader(open(os.path.join(sample, "fall.csv"))))
    keys = [f"{r['seed']}:{r['seat']}" for r in recs]
    units = sorted(set(keys))
    index = {u: i for i, u in enumerate(units)}
    unit_of_decision = np.array([index[k] for k in keys])
    bands = []
    for lo, hi in zip(BANDS6[:-1], BANDS6[1:]):
        bands.append(Band(d, (d.own >= lo) & (d.own < hi), unit_of_decision))
    return units, bands, len(keys)


def unit_loglik(bands, weights, n_units):
    """[n_units, K] summed log-likelihood of each seat-game's decisions under each component."""
    out = np.zeros((n_units, K))
    for b, band_w in zip(bands, zip(*weights)):
        for k in range(K):
            np.add.at(out[:, k], b.unit, b.loglik(band_w[k]))
    return out


def mixture_ll(U, decisions):
    m = U.max(1, keepdims=True)
    return float((np.log(np.exp(U - m).mean(1)) + m[:, 0]).sum() / decisions)


def responsibilities(U):
    R = np.exp(U - U.max(1, keepdims=True))
    return R / R.sum(1, keepdims=True)


def em(units, bands, decisions, restart, max_iter):
    rng = np.random.default_rng(restart)
    R = rng.dirichlet(np.ones(K), size=len(units))
    weights = [[np.zeros(b.Z.shape[1]) for b in bands] for _ in range(K)]
    history = []
    for it in range(max_iter):
        for k in range(K):
            weights[k] = [b.fit(R[b.unit, k], w0) for b, w0 in zip(bands, weights[k])]
        U = unit_loglik(bands, weights, len(units))
        ll = mixture_ll(U, decisions)
        history.append(ll)
        R = responsibilities(U)
        print(f"  restart {restart} iteration {it + 1}: mean log-likelihood {ll:.6f}", flush=True)
        if it > 0 and ll - history[-2] < 1e-5:
            break
    return weights, R, history


def export(weights, bands, order, note):
    models = []
    for k in order:
        models.append({"note": note, "features": FEATURES, "bands": [
            {"minOwnMove": lo, "maxOwnMove": hi, "weights": [float(x) for x in w / b.sd]}
            for (lo, hi), w, b in zip(zip(BANDS6[:-1], BANDS6[1:]), weights[k], bands)]})
    return models


def agreement(a, b):
    """Fraction of seat-games with equal hard assignments under the best permutation of b's labels."""
    return max(float(np.mean(a == np.array(p)[b])) for p in itertools.permutations(range(K)))


def fit(sample, out, restarts, max_iter):
    units, bands, decisions = load(sample)
    labels = json.load(open(os.path.join(sample, "labels.json")))
    truth = np.array([labels[u] for u in units])
    runs = []
    for r in range(restarts):
        weights, R, history = em(units, bands, decisions, r, max_iter)
        drops = [b - a for a, b in zip(history, history[1:]) if b - a < -1e-9]
        runs.append({"restart": r, "weights": weights, "R": R, "history": history, "drops": drops})
    best = max(runs, key=lambda x: x["history"][-1])
    low = min(runs, key=lambda x: x["history"][-1])
    note = f"v6 protocol 8 unlabelled EM fit of {os.path.basename(sample.rstrip('/'))}"
    meta = {"sample": sample, "seat_games": len(units), "decisions": decisions, "selected_restart": best["restart"],
            "lowest_restart": low["restart"], "restarts": []}
    hard_best = best["R"].argmax(1)
    for run in runs:
        hard = run["R"].argmax(1)
        meta["restarts"].append({
            "restart": run["restart"], "iterations": len(run["history"]), "final_loglik": run["history"][-1],
            "likelihood_drops": run["drops"], "agreement_with_selected": agreement(hard_best, hard),
            "agreement_with_true_labels": agreement(truth, hard)})
    for name, run, path in (("selected", best, out), ("lowest", low, out[:-5] + ".low.json")):
        order = list(np.argsort(-run["R"].sum(0), kind="stable"))
        json.dump(export(run["weights"], bands, order, note), open(path, "w"))
        hard = run["R"].argmax(1)
        # For reporting only: which true policy each written component matches best.
        perm = max(itertools.permutations(range(K)),
                   key=lambda p: np.mean(truth == np.array(p)[hard]))
        meta[name] = {"path": os.path.basename(path), "component_order": [int(x) for x in order],
                      "component_shares": [float(run["R"][:, k].mean()) for k in order],
                      "true_policy_of_written_component": [int(perm[k]) for k in order],
                      "agreement_with_true_labels": agreement(truth, hard)}
    json.dump(meta, open(out + ".meta.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in meta.items() if k != "restarts"}, indent=1))
    print(json.dumps([{k: r[k] for k in ("restart", "iterations", "final_loglik", "agreement_with_true_labels")}
                      for r in meta["restarts"]]))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["merge", "fit"])
    ap.add_argument("sample")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--restarts", type=int, default=8)
    ap.add_argument("--max-iter", type=int, default=60)
    a = ap.parse_args()
    merge(a.sample) if a.cmd == "merge" else fit(a.sample, a.out, a.restarts, a.max_iter)
