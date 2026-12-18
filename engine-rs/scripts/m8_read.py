"""v5.6 M8 read-out (research_paper/v56_m8_time_rate_preregistered.md): points per change in search budget at pro.

P-2X against the M7c control on its 800 seeds; P-HALF against the same control on the complete 100-seed blocks only.
Usage: python engine-rs/scripts/m8_read.py tmp/mac-m8
"""
import glob, json, math, os, sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from hq_tools import boot, games  # noqa: E402

H = sys.argv[1]
G = f"{H}/games"
BASE = 108_600_000


def by_seed(c: dict, a: dict, seeds: set | None = None):
    keys = sorted(k for k in set(c) & set(a) if seeds is None or k[0] in seeds)
    ss = sorted({k[0] for k in keys})
    idx = {s: i for i, s in enumerate(ss)}
    d = np.zeros((2, len(ss))); n = np.zeros(len(ss))
    for k in keys:
        i = idx[k[0]]; d[:, i] += [a[k][0] - c[k][0], a[k][1] - c[k][1]]; n[i] += 1
    assert (n == 4).all(), "every seed needs all four rotations"
    return d / n, ss


def row(label: str, d: np.ndarray, seeds: list) -> dict:
    ci, fci = boot(d[0]), boot(d[1])
    return {"comparison": label, "seeds": len(seeds), "diff": float(d[0].mean()), "diffCI": ci,
            "firstDiff": float(d[1].mean()), "firstDiffCI": fci}


def ms(path: str) -> float | None:
    if not os.path.exists(path):
        return None
    v = [m for line in open(path) if line.strip() for m in json.loads(line)["blokeeMs"][4:]]
    return float(np.mean(v)) if v else None


control = games(f"{G}/confirm-pro-control.jsonl")
out = {"rows": [], "msPerMove": {"control": ms(f"{G}/confirm-pro-control.timing.jsonl")}}
two = games(f"{G}/m8-pro-P-2X.jsonl")
d2, s2 = by_seed(control, two)
out["rows"].append(row("P-2X - control (all seeds)", d2, s2))
out["msPerMove"]["P-2X"] = ms(f"{G}/m8-pro-P-2X.timing.jsonl")

half, half_seeds, ms_half = {}, set(), []
for f in sorted(glob.glob(f"{G}/half*-pro-P-HALF.jsonl")):
    g = games(f)
    k = int(os.path.basename(f)[4:].split("-")[0])
    block = set(range(BASE + 100 * k, BASE + 100 * (k + 1)))
    if len(g) == 400 and {s for s, _ in g} == block:  # complete blocks only
        half.update(g); half_seeds |= block
        t = ms(f.replace(".jsonl", ".timing.jsonl"))
        if t is not None:
            ms_half.append(t)
if half:
    dh, sh = by_seed(control, half, half_seeds)
    out["rows"].append(row("control - P-HALF (complete blocks)", -dh, sh))
    d2b, s2b = by_seed(control, two, half_seeds)
    out["rows"].append(row("P-2X - control (same blocks)", d2b, s2b))
    out["msPerMove"]["P-HALF"] = float(np.mean(ms_half)) if ms_half else None
json.dump(out, open(f"{H}/m8-read.json", "w"), indent=1)
for r in out["rows"]:
    print(f"{r['comparison']:38s} seeds {r['seeds']:4d}  {r['diff']:+.2f} [{r['diffCI'][0]:+.2f}, {r['diffCI'][1]:+.2f}]  "
          f"first {100*r['firstDiff']:+.1f} pp [{100*r['firstDiffCI'][0]:+.1f}, {100*r['firstDiffCI'][1]:+.1f}]")
print("ms/move", {k: (round(v) if v else None) for k, v in out["msPerMove"].items()})
