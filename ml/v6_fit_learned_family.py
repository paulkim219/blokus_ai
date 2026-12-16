"""v6 protocol 7: fit the held-out family from labelled earlier games (docs/V6_OPPONENT_REPLAY.md).

    python3 ml/v6_fit_learned_family.py <dump-dir> <seed-base> <G> <out.json> [--check-dir DIR]

<dump-dir>/f{0,1,2} are n11_features dumps of examples/v6_league_games.rs output for one training
sample (policy k = TRANSFER_PROFILES[k]). Every decision of policy k in games seed-base .. seed-base+G-1
is used; the split by seed digit is ignored. Writes the three models as a JSON list in TRANSFER_PROFILES
order (the replay's V6_LEARNED_MODELS), and <out>.meta.json with the training counts and, with
--check-dir, each fit's mean log-likelihood per action on that directory's held-out games (seeds ending
in 4 or 9) beside the true policy's.
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n11_fit_prior import BANDS6, FEATURES, Dump, fit_band, metrics, scores  # noqa: E402

ORDER = ["l7-imitation", "next-seat-response", "edge-preservation"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dumps")
    ap.add_argument("seed_base", type=int)
    ap.add_argument("games", type=int)
    ap.add_argument("out")
    ap.add_argument("--check-dir")
    a = ap.parse_args()
    models, meta = [], {"seed_base": a.seed_base, "games": a.games, "order": ORDER, "bands": BANDS6,
                        "l2": 1e-3, "policies": []}
    for k in range(3):
        d = Dump(os.path.join(a.dumps, f"f{k}"))
        keep = (d.seed >= a.seed_base) & (d.seed < a.seed_base + a.games)
        bands, log = [], []
        for lo, hi in zip(BANDS6[:-1], BANDS6[1:]):
            m = keep & (d.own >= lo) & (d.own < hi)
            if not m.any():
                raise SystemExit(f"policy {k}: no training decisions in own-move band {lo}-{hi - 1}")
            w, res = fit_band(d.block(m))
            bands.append({"minOwnMove": lo, "maxOwnMove": hi, "weights": [float(x) for x in w]})
            log.append({"band": [lo, hi], "decisions": int(m.sum()), "iterations": int(res.nit),
                        "converged": bool(res.success)})
        models.append({"note": f"v6 protocol 7 fit of {ORDER[k]} from games {a.seed_base}..{a.seed_base + a.games - 1}",
                       "features": FEATURES, "bands": bands})
        meta["policies"].append({"policy": ORDER[k], "decisions": int(keep.sum()),
                                 "games_present": int(len(set(d.seed[keep]))), "bands": log})
    if a.check_dir:
        for k in range(3):
            d = Dump(os.path.join(a.check_dir, f"f{k}"))
            test = d.block(d.test)
            truth = json.load(open(os.path.join(a.check_dir, f"policy-{k}.true.json")))
            fit = metrics(scores(test, models[k]), test)["loglik"]
            true = metrics(scores(test, truth), test)["loglik"]
            meta["policies"][k]["check"] = {"decisions": test.decisions, "fitted_loglik": fit, "true_loglik": true,
                                            "fitted_minus_true": fit - true}
    with open(a.out, "w") as f:
        json.dump(models, f)
    with open(a.out + ".meta.json", "w") as f:
        json.dump(meta, f, indent=1)
    print(json.dumps([{k: v for k, v in p.items() if k != "bands"} for p in meta["policies"]]))


if __name__ == "__main__":
    main()
