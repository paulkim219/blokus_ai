"""v6 protocol 9, secondary diagnostic (descriptive): how much does knowing a Pentobi level (1-7) add over seat colour?

    python3 ml/v6_level_oracle.py <n11-dump> <out.json> <label>...

<label>s are the ladder labels (e.g. ladder-L1-vs-L2) in the dump's file order. Seat-aware models, one logit per
seat colour and band (n11 features): S fitted on all levels, O_l on level l only. Fitted on seeds with seed mod
3 != 2; each held-out decision is scored by S and by its true level's O. Bootstrap over held-out seeds.
"""
import csv
import json
import os
import sys
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n11_fit_prior import Dump  # noqa: E402
from p4_fit_prior import segment_softmax_stats  # noqa: E402
from v6_pentobi_discovery import BANDS, COLORS  # noqa: E402
from v6_search_prediction import boot, fit  # noqa: E402


def load(prefix, labels):
    d = Dump(prefix)
    recs = list(csv.DictReader(open(prefix + ".csv")))
    f = np.array([int(r["file"]) for r in recs])
    seat = np.array([int(r["seat"]) for r in recs])
    lone = np.array([COLORS.index(r["lone"]) for r in recs])
    ch = np.array([int(labels[i].split("-")[1][1:]) for i in f])
    cp = np.array([int(labels[i].split("-")[3][1:]) for i in f])
    level = np.where(seat == lone, ch, cp)
    return d, seat, level, d.seed % 3 == 2


def cell(args):
    prefix, labels, colour = args
    d, seat, level, test = load(prefix, labels)
    out = []
    for lo, hi in BANDS:
        band = (d.own >= lo) & (d.own < hi) & (seat == colour)
        models = {"S": band & ~test}
        for lv in sorted(set(level)):
            models[lv] = band & ~test & (level == lv)
        weights = {}
        for name, m in models.items():
            b = d.block(m)
            weights[name] = fit(b.X, b.starts, b.counts, b.label_rows)
        tm = band & test
        b = d.block(tm)
        idx = np.nonzero(tm)[0]
        lls = {}
        for name, w in weights.items():
            s = b.X @ w
            lse, _ = segment_softmax_stats(s, b.starts, b.counts)
            lls[name] = s[b.label_rows] - lse
        own_level = np.array([lls[lv][i] for i, lv in enumerate(level[idx])])
        out.append((idx, lls["S"], own_level))
        print(f"colour {colour} band {lo}-{hi - 1} done", flush=True)
    return out


def main(prefix, out, labels):
    d, seat, level, test = load(prefix, labels)
    S = np.full(len(seat), np.nan)
    O = np.full(len(seat), np.nan)
    with Pool(4) as pool:
        for res in pool.map(cell, [(prefix, labels, c) for c in range(4)]):
            for idx, s, o in res:
                S[idx], O[idx] = s, o
    t = np.nonzero(test)[0]
    assert np.isfinite(S[t]).all() and np.isfinite(O[t]).all()

    def diff(mask=None):
        keep = t if mask is None else t[mask[t]]
        per = {}
        for sd, v in zip(d.seed[keep], O[keep] - S[keep]):
            per.setdefault(int(sd), []).append(v)
        return boot({k: float(np.mean(v)) for k, v in per.items()})

    r = {"labels": labels, "test_decisions": int(len(t)), "oracle_minus_seat_colour": diff(),
         "by_level": {str(lv): diff(level == lv) for lv in sorted(set(level))},
         "by_band": {f"{lo}-{hi - 1}": diff((d.own >= lo) & (d.own < hi)) for lo, hi in BANDS},
         "by_level_moves_3_plus": {str(lv): diff((level == lv) & (d.own >= 3)) for lv in sorted(set(level))}}
    print(json.dumps(r, indent=1))
    json.dump(r, open(out, "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
