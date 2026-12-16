"""v5.6 teacher pilot: does search add to the network teacher in predicting Pentobi's moves? (research_paper/v56_teacher_search_preregistered.md)

    python3 ml/v56_teacher_prediction.py <n11-dump> <prefix> <out.json>

<prefix>.teacher.f32 and <prefix>.search.{f32,csv} come from examples/v56_teacher_features.rs on the dump's files,
row-aligned (checked). Seat-aware models, one logit per seat colour and band, fitted on seeds with seed mod 3 != 2
and scored on the rest:
  A   n11 features (39)            T0  ln(teacher prior) alone
  T   A + ln(teacher prior)        TS  T + the 6 search features
"""
import json
import os
import sys
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from p4_fit_prior import segment_softmax_stats  # noqa: E402
from v6_pentobi_discovery import BANDS, LEVELS  # noqa: E402
from v6_search_prediction import boot, fit, load  # noqa: E402

MODELS = ["A", "T0", "T", "TS"]


def design(data, S, Tch, mask, model):
    b = data.dump.block(mask)
    idx = np.nonzero(mask)[0]
    offs = np.arange(int(b.counts.sum())) - np.repeat(b.starts, b.counts)
    sel = np.repeat(data.dump.start[idx], b.counts) + offs
    t = Tch[sel].astype(np.float64)[:, None]
    cols = {"A": [b.X], "T0": [t], "T": [b.X, t], "TS": [b.X, t, S[sel].astype(np.float64)]}[model]
    return np.hstack(cols), b.starts, b.counts, b.label_rows, idx


def cell(args):
    dump, prefix, colour = args
    data, S = load(dump, prefix)
    Tch = np.fromfile(prefix + ".teacher.f32", dtype="<f4")
    out = {}
    for lo, hi in BANDS:
        band = (data.own >= lo) & (data.own < hi) & (data.seat == colour)
        for m in MODELS:
            X, st, ct, lr, _ = design(data, S, Tch, band & ~data.test, m)
            w = fit(X, st, ct, lr)
            X, st, ct, lr, idx = design(data, S, Tch, band & data.test, m)
            s = X @ w
            lse, _ = segment_softmax_stats(s, st, ct)
            out[(m, lo)] = (idx, s[lr] - lse)
        print(f"colour {colour} band {lo}-{hi - 1} done", flush=True)
    return out


def main(dump, prefix, out):
    data, _ = load(dump, prefix)
    Tch = np.fromfile(prefix + ".teacher.f32", dtype="<f4")
    assert len(Tch) == len(data.dump.rows), "teacher rows do not match the dump"
    ll = {m: np.full(len(data.seed), np.nan) for m in MODELS}
    with Pool(4) as pool:
        for res in pool.map(cell, [(dump, prefix, c) for c in range(4)]):
            for (m, _), (idx, v) in res.items():
                ll[m][idx] = v
    test = np.nonzero(data.test)[0]
    assert all(np.isfinite(ll[m][test]).all() for m in MODELS)
    label = data.dump.rows["label"].astype(bool)
    raw_teacher = Tch[label].astype(np.float64)  # ln p_teacher(played), per decision

    def diff(a, b, mask=None):
        keep = test if mask is None else test[mask[test]]
        per = {}
        for s, v in zip(data.seed[keep], ll[a][keep] - ll[b][keep]):
            per.setdefault(int(s), []).append(v)
        return boot({s: float(np.mean(v)) for s, v in per.items()})

    r = {"prefix": os.path.basename(prefix), "test_decisions": int(len(test)),
         "mean_loglik": {m: float(np.mean(ll[m][test])) for m in MODELS},
         "raw_teacher_mean_loglik": float(np.mean(raw_teacher[test]))}
    r["primary_TS_minus_T"] = diff("TS", "T")
    p = r["primary_TS_minus_T"]
    r["decision"] = ("worth distilling" if p["ci95"][0] > 0 and p["mean"] >= 0.10
                     else "modest" if p["ci95"][0] > 0 else "null")
    r["T_minus_A"] = diff("T", "A")
    r["T_minus_T0"] = diff("T", "T0")
    r["TS_minus_A"] = diff("TS", "A")
    r["TS_minus_T_by_band"] = {f"{lo}-{hi - 1}": diff("TS", "T", (data.own >= lo) & (data.own < hi)) for lo, hi in BANDS}
    r["T_minus_A_by_band"] = {f"{lo}-{hi - 1}": diff("T", "A", (data.own >= lo) & (data.own < hi)) for lo, hi in BANDS}
    r["TS_minus_T_by_level"] = {str(lv): diff("TS", "T", data.level == lv) for lv in LEVELS}
    import csv
    meta = list(csv.DictReader(open(prefix + ".search.csv")))
    tt = np.array([int(m["teacher_top_played"]) for m in meta])
    r["top_is_played"] = {"teacher": float(tt.mean()), "search": float(data.top_played.mean()),
                          "teacher_by_level": {str(lv): float(tt[data.level == lv].mean()) for lv in LEVELS},
                          "search_by_level": {str(lv): float(data.top_played[data.level == lv].mean()) for lv in LEVELS}}
    print(json.dumps(r, indent=1))
    json.dump(r, open(out, "w"), indent=1)


if __name__ == "__main__":
    main(*sys.argv[1:4])
