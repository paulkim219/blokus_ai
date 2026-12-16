"""v6 learned-family feasibility (descriptive, not preregistered).

How many earlier league games are needed to fit the three held-out policies well enough for seat
inference? Fits each policy (6-band multinomial logit, as ml/n11_fit_prior.py) on its decisions from the
first G training games (seeds not ending in 4 or 9), and scores held-out games (seeds ending in 4 or 9)
against the true weights. Inputs come from examples/v6_league_games.rs and examples/n11_features.rs.

    python3 ml/v6_learned_family_feasibility.py tmp/v6-learned-feas
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n11_fit_prior import BANDS6, Block, Dump, fit_band, metrics, scores  # noqa: E402

GS = [8, 16, 32, 64, 128, 256, 800]


def fit(dump, mask):
    bands = []
    for lo, hi in zip(BANDS6[:-1], BANDS6[1:]):
        m = mask & (dump.own >= lo) & (dump.own < hi)
        if not m.any():
            bands.append({"minOwnMove": lo, "maxOwnMove": hi, "weights": [0.0] * 39})
            continue
        w, _ = fit_band(dump.block(m))
        bands.append({"minOwnMove": lo, "maxOwnMove": hi, "weights": [float(x) for x in w]})
    return {"bands": bands}


def main(d):
    dumps = [Dump(os.path.join(d, f"f{k}")) for k in range(3)]
    truth = [json.load(open(os.path.join(d, f"policy-{k}.true.json"))) for k in range(3)]
    stored = json.load(open(os.path.join(d, "truth.json")))
    train_seeds = sorted({int(s) for dp in dumps for s in dp.seed[~dp.test]})
    tests = [dp.block(dp.test) for dp in dumps]
    out = {"check": [], "curve": {}}
    for k in range(3):
        ll = metrics(scores(tests[k], truth[k]), tests[k])["loglik"]
        out["check"].append({"policy": k, "python_true_test_loglik": ll, "rust_true_test_loglik": stored[k]["test"]["loglik"]})
    # Cross log-likelihood under the true family: how separable the policies are per action.
    true_cross = [[metrics(scores(tests[k], truth[j]), tests[k])["loglik"] for j in range(3)] for k in range(3)]
    out["true_cross"] = true_cross
    for G in GS:
        keep = set(train_seeds[:G])
        fitted = []
        decisions = []
        for dp in dumps:
            mask = (~dp.test) & np.isin(dp.seed, list(keep))
            decisions.append(int(mask.sum()))
            fitted.append(fit(dp, mask))
        cross = [[metrics(scores(tests[k], fitted[j]), tests[k])["loglik"] for j in range(3)] for k in range(3)]
        # Per action: fitted own-policy loss against the truth, and the log-likelihood ratio that drives
        # the seat posterior (own policy vs the mean of the other two), fitted vs true.
        row = {"train_decisions": decisions,
               "own_fit_minus_true": [cross[k][k] - true_cross[k][k] for k in range(3)],
               "llr_fitted": [cross[k][k] - (cross[k][(k + 1) % 3] + cross[k][(k + 2) % 3]) / 2 for k in range(3)],
               "llr_true": [true_cross[k][k] - (true_cross[k][(k + 1) % 3] + true_cross[k][(k + 2) % 3]) / 2 for k in range(3)],
               "cross": cross}
        out["curve"][G] = row
        print(G, json.dumps({k: v for k, v in row.items() if k != "cross"}), flush=True)
    json.dump(out, open(os.path.join(d, "feasibility.json"), "w"), indent=1)
    print(json.dumps(out["check"], indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
