"""v6 protocol 9 stage A2: does the opponent's level matter once a short v5 search is known? (docs/V6_OPPONENT_REPLAY.md)

    python3 ml/v6_search_prediction.py <n11-dump> <search-prefix> <out.json>

<n11-dump> is the stage A dump (four ladder files in FILES order); <search-prefix>.search.{f32,csv} comes from
examples/v6_search_features.rs on the same files, row-aligned (checked). Seat-aware models, one logit per seat
colour and band, fitted on seeds with seed mod 3 != 2 and scored on the rest:
  A  n11 features (39)                    B  A + 6 search features
  C  B + search × 1[L5] + search × 1[L7]  (known level, L6 the base)
"""
import csv
import json
import os
import random
import sys
from multiprocessing import Pool

import numpy as np
from scipy.optimize import minimize

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from p4_fit_prior import segment_softmax_stats  # noqa: E402
from v6_pentobi_discovery import BANDS, LEVELS, Data  # noqa: E402

L2 = 1e-3
NS = 6
MODELS = ["A", "B", "C"]


def load(dump, search):
    data = Data(dump)
    S = np.fromfile(search + ".search.f32", dtype="<f4").reshape(-1, NS)
    assert len(S) == len(data.dump.rows), "search rows do not match the dump"
    meta = list(csv.DictReader(open(search + ".search.csv")))
    assert len(meta) == len(data.seed)
    for i, m in enumerate(meta):
        assert int(m["seed"]) == data.seed[i] and int(m["seat"]) == data.seat[i] and int(m["ply"]) == data.ply[i] \
            and int(m["legal"]) == data.dump.n[i], f"decision {i} is misaligned"
    data.source = np.array([m["source"] for m in meta])
    data.top_played = np.array([int(m["top_played"]) for m in meta])
    return data, S


def design(data, S, mask, model):
    """Candidate rows of the masked decisions: features of the model, plus segment layout and labels."""
    b = data.dump.block(mask)
    idx = np.nonzero(mask)[0]
    offs = np.arange(int(b.counts.sum())) - np.repeat(b.starts, b.counts)
    sel = np.repeat(data.dump.start[idx], b.counts) + offs
    cols = [b.X]
    if model in ("B", "C"):
        s = S[sel].astype(np.float64)
        cols.append(s)
        if model == "C":
            lv = np.repeat(data.level[idx], b.counts)
            cols += [s * (lv == 5)[:, None], s * (lv == 7)[:, None]]
    return np.hstack(cols), b.starts, b.counts, b.label_rows, idx


def fit(X, starts, counts, label_rows):
    mu, sd = X.mean(0), X.std(0)
    sd[sd < 1e-9] = 1.0
    Z = (X - mu) / sd
    Zl = Z[label_rows]
    D = len(label_rows)

    def f(w):
        s = Z @ w
        lse, p = segment_softmax_stats(s, starts, counts)
        return (lse - s[label_rows]).sum() / D + 0.5 * L2 * w @ w, (Z.T @ p - Zl.sum(0)) / D + L2 * w

    w = minimize(f, np.zeros(Z.shape[1]), jac=True, method="L-BFGS-B", options={"maxiter": 2000}).x
    return w / sd


def cell(args):
    dump, search, colour = args
    data, S = load(dump, search)
    out = {}
    for bi, (lo, hi) in enumerate(BANDS):
        band = (data.own >= lo) & (data.own < hi) & (data.seat == colour)
        for m in MODELS:
            X, st, ct, lr, _ = design(data, S, band & ~data.test, m)
            w = fit(X, st, ct, lr)
            X, st, ct, lr, idx = design(data, S, band & data.test, m)
            s = X @ w
            lse, _ = segment_softmax_stats(s, st, ct)
            out[(m, bi)] = (idx, s[lr] - lse)
        print(f"colour {colour} band {lo}-{hi - 1} done", flush=True)
    return out


def boot(per_seed):
    x = [per_seed[s] for s in sorted(per_seed)]
    rng = random.Random(611)
    b = sorted(float(np.mean(rng.choices(x, k=len(x)))) for _ in range(2000))
    return {"mean": float(np.mean(x)), "ci95": [b[49], b[1949]], "test_seeds": len(x)}


def main(dump, search, out):
    data, _ = load(dump, search)
    ll = {m: np.full(len(data.seed), np.nan) for m in MODELS}
    with Pool(4) as pool:
        for res in pool.map(cell, [(dump, search, c) for c in range(4)]):
            for (m, _), (idx, v) in res.items():
                ll[m][idx] = v
    test = np.nonzero(data.test)[0]
    assert all(np.isfinite(ll[m][test]).all() for m in MODELS)

    def diff(a, b, mask=None):
        keep = test if mask is None else test[mask[test]]
        d = ll[a][keep] - ll[b][keep]
        per = {}
        for s, v in zip(data.seed[keep], d):
            per.setdefault(int(s), []).append(v)
        return boot({s: float(np.mean(v)) for s, v in per.items()})

    r = {"search": os.path.basename(search), "test_decisions": int(len(test)),
         "mean_loglik": {m: float(np.mean(ll[m][test])) for m in MODELS}}
    r["primary_C_minus_B"] = diff("C", "B")
    p = r["primary_C_minus_B"]
    r["decision"] = ("level matters" if p["ci95"][0] > 0 and p["mean"] >= 0.010
                     else "small" if p["ci95"][0] > 0 else "null")
    r["secondary_B_minus_A"] = diff("B", "A")
    r["C_minus_A"] = diff("C", "A")
    r["C_minus_B_by_level"] = {str(lv): diff("C", "B", data.level == lv) for lv in LEVELS}
    r["B_minus_A_by_level"] = {str(lv): diff("B", "A", data.level == lv) for lv in LEVELS}
    r["C_minus_B_by_band"] = {f"{lo}-{hi - 1}": diff("C", "B", (data.own >= lo) & (data.own < hi)) for lo, hi in BANDS}
    r["B_minus_A_by_band"] = {f"{lo}-{hi - 1}": diff("B", "A", (data.own >= lo) & (data.own < hi)) for lo, hi in BANDS}
    r["search_top_is_played"] = {
        "by_level_all_decisions": {str(lv): float(data.top_played[data.level == lv].mean()) for lv in LEVELS},
        "by_level_searched_decisions": {str(lv): float(data.top_played[(data.level == lv) & (data.source == "search")].mean())
                                        for lv in LEVELS},
        "sources": {s: int(np.sum(data.source == s)) for s in sorted(set(data.source))}}
    print(json.dumps(r, indent=1))
    json.dump(r, open(out, "w"), indent=1)


if __name__ == "__main__":
    main(*sys.argv[1:4])
