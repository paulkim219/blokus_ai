"""v5.6 M11g read-out (research_paper/v56_m11g_adaptive_game_preregistered.md): adaptive stop rule vs v5.5e-pro in games.

Control: M7c's control games on seeds 108,600,000-799, plus this run's control blocks on 108,600,800-3,199.
Adaptive: this run's games on all 3,200 seeds. Paired by seed (all four rotations required), 2,000 seed resamples.
Usage: python engine-rs/scripts/m11g_read.py tmp/mac-m11g
"""
import glob, json, os, sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from hq_tools import boot, games  # noqa: E402

H = sys.argv[1]
G = f"{H}/games"
BASE, N = 108_600_000, 3_200


def merged(paths):
    out = {}
    for p in paths:
        out.update(games(p))
    return out


def ms(paths):
    v = [m for p in paths if os.path.exists(p) for line in open(p) if line.strip() for m in json.loads(line)["blokeeMs"][4:]]
    return float(np.mean(v)) if v else None


def paired(c, a, seeds):
    ss = sorted(seeds)
    d = np.zeros((2, len(ss)))
    for i, s in enumerate(ss):
        keys = [k for k in c if k[0] == s]
        assert len(keys) == 4 and all(k in a for k in keys), f"seed {s}: needs all four rotations in both arms"
        d[:, i] = np.mean([[a[k][0] - c[k][0], a[k][1] - c[k][1]] for k in keys], axis=0)
    return d


def row(label, d):
    ci, fci = boot(d[0]), boot(d[1])
    return {"comparison": label, "seeds": d.shape[1], "diff": float(d[0].mean()), "diffCI": ci,
            "firstDiff": float(d[1].mean()), "firstDiffCI": fci}


ctl_files = ["tmp/mac-m7c/games/confirm-pro-control.jsonl"] + sorted(glob.glob(f"{G}/new*-pro-control.jsonl"))
ada_files = [f"{G}/reuse-pro-adaptive.jsonl"] + sorted(glob.glob(f"{G}/new*-pro-adaptive.jsonl"))
c, a = merged(ctl_files), merged(ada_files)
seeds = {s for s, _ in a} & {s for s, _ in c}
everything = set(range(BASE, BASE + N))
out = {"complete": seeds == everything, "rows": []}
if not out["complete"]:
    print(f"WARNING: {len(seeds)} of {N} seeds have both arms; the preregistered read needs all of them")
d = paired(c, a, seeds)
order = sorted(seeds)
pick = lambda f: d[:, [i for i, s in enumerate(order) if f(s)]]
out["rows"].append(row("PRIMARY adaptive - control (all seeds)", d))
out["rows"].append(row("reused control seeds 000-799", pick(lambda s: s < BASE + 800)))
out["rows"].append(row("new seeds 800-3,199 (both arms this run)", pick(lambda s: s >= BASE + 800)))
out["rows"].append(row("excluding M9 tuning/held-out seeds 000-099", pick(lambda s: s >= BASE + 100)))
r = out["rows"][0]
out["verdict"] = "PASS" if r["diffCI"][0] > 0 and r["firstDiffCI"][1] >= 0 else "FAIL"
out["msPerMove"] = {
    "control (M7c, seeds 000-799)": ms(["tmp/mac-m7c/games/confirm-pro-control.timing.jsonl"]),
    "adaptive (seeds 000-799)": ms([f"{G}/reuse-pro-adaptive.timing.jsonl"]),
    "control (new blocks)": ms([f.replace(".jsonl", ".timing.jsonl") for f in ctl_files[1:]]),
    "adaptive (new blocks)": ms([f.replace(".jsonl", ".timing.jsonl") for f in ada_files[1:]]),
}
json.dump(out, open(f"{H}/m11g-read.json", "w"), indent=1)
for r in out["rows"]:
    print(f"{r['comparison']:44s} seeds {r['seeds']:4d}  {r['diff']:+.2f} [{r['diffCI'][0]:+.2f}, {r['diffCI'][1]:+.2f}]  "
          f"first {100*r['firstDiff']:+.1f} pp [{100*r['firstDiffCI'][0]:+.1f}, {100*r['firstDiffCI'][1]:+.1f}]")
print("verdict:", out["verdict"])
print("ms/move", {k: (round(v) if v else None) for k, v in out["msPerMove"].items()})
