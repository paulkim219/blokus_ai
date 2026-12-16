"""Summarize L7 and Pro choices from the same Pro prefixes, with a paired bootstrap."""
from pathlib import Path
import json

import numpy as np

D = Path(__file__).resolve().parent
d = np.sort(np.genfromtxt(D / "same_board.csv", delimiter=",", names=True, dtype=int), order="id")
assert len(d) == len(set(d["seed"])) == 256
assert np.array_equal(d["id"], np.arange(256))
assert np.all(d["seat"] == d["id"] % 4)
old = np.genfromtxt(D / "opportunity.csv.gz", delimiter=",", names=True, dtype=int)
lookup = {(r["seed"], r["mover"]): r for r in old if r["turn"] == 4 and r["pro"]}
for r in d:
    ref = lookup[r["seed"], r["seat"]]
    assert r["before"] == ref["before"] and r["before"]-r["pro_after"] == ref["removed"]
rng = np.random.default_rng(41215)
res = {}
for seat, label in enumerate(["blue", "green", "purple", "yellow", "all"]):
    q = d[d["seat"] == seat] if seat < 4 else d
    p = 100 * (1 - q["pro_after"] / q["before"])
    l = 100 * (1 - q["l7_after"] / q["before"])
    # Distinct seeds per position. Preserve the exact 64-per-color allocation.
    delta = (p - l).reshape(64, -1)
    draws = np.column_stack([rng.choice(x, size=(10000,64)).mean(axis=1) for x in delta.T]).mean(axis=1)
    res[label] = dict(n=len(q),identical=int((q["pro_move"]==q["l7_move"]).sum()),
                      pro_pct=float(p.mean()),l7_pct=float(l.mean()),
                      gap_pp_95=[float(delta.mean()),*np.quantile(draws,[.025,.975]).tolist()],
                      own_legal_gap=float((q["pro_mobility"]-q["l7_mobility"]).mean()))
    print(label,res[label])
(D/"same_board.json").write_text(json.dumps(res,indent=2)+"\n")
