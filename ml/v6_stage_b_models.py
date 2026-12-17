"""v6 protocol 10 stage B: export the seat-aware L1/L4/L7 level models as engine prior models (docs/V6_OPPONENT_REPLAY.md).

    python3 ml/v6_stage_b_models.py <n11-dump> <games.moves.jsonl> <out.json>

The same fit as protocol 10 stage A (ml/v6_mixed_identification.py): one n11 6-band multinomial logit per level
(1, 4, 7) and seat colour, L2 1e-3 on standardised training columns, fitted on the training seeds only
(seed mod 3 != 2). Writes a JSON list of 12 PriorModels, index = level_index * 4 + colour (engine seat order
blue, green, purple, yellow), and <out>.check.json: for the first 400 held-out decisions, each model's log
probability of the played move, to check the engine's scoring against this fit.
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n11_fit_prior import FEATURES  # noqa: E402
from p4_fit_prior import segment_softmax_stats  # noqa: E402
from v6_mixed_identification import LEVELS, load  # noqa: E402
from v6_pentobi_discovery import BANDS  # noqa: E402
from v6_search_prediction import fit  # noqa: E402


def main(prefix, moves, out):
    d, seed, lone, seat, ply, level, test = load(prefix, moves)
    models, meta = [], []
    for li, lv in enumerate(LEVELS):
        for c in range(4):
            bands = []
            for lo, hi in BANDS:
                m = (d.own >= lo) & (d.own < hi) & (seat == c) & (level == lv) & ~test
                assert m.any(), (lv, c, lo)
                b = d.block(m)
                w = fit(b.X, b.starts, b.counts, b.label_rows)
                bands.append({"minOwnMove": int(lo), "maxOwnMove": int(hi), "weights": [float(x) for x in w]})
                meta.append({"level": lv, "colour": c, "band": [int(lo), int(hi)], "decisions": int(m.sum())})
            models.append({"note": f"v6 protocol 10 stage B: Pentobi L{lv}, colour {c}, training seeds (seed mod 3 != 2)",
                           "features": FEATURES, "bands": bands})
            print(f"L{lv} colour {c} fitted", flush=True)
    json.dump(models, open(out, "w"))
    # Scoring check: held-out decisions, log p(played move) under every model of that decision's colour.
    idx = np.nonzero(test)[0][:400]
    check = []
    for i in idx:
        b = d.block(np.isin(np.arange(len(seed)), [i]))
        row = {"seed": int(seed[i]), "lone": lone[i], "seat": int(seat[i]), "ply": int(ply[i]), "logp": []}
        for li in range(3):
            m = models[li * 4 + int(seat[i])]
            band = next(x for x in m["bands"] if x["minOwnMove"] <= d.own[i] < x["maxOwnMove"])
            s = b.X @ np.array(band["weights"])
            lse, _ = segment_softmax_stats(s, b.starts, b.counts)
            row["logp"].append(float(s[b.label_rows[0]] - lse[0]))
        check.append(row)
    json.dump({"fits": meta, "check": check}, open(out.replace(".json", "") + ".check.json", "w"), indent=0)


if __name__ == "__main__":
    main(*sys.argv[1:4])
