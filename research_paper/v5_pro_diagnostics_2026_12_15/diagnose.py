"""Compare blocking opportunities in four-seat blocks and audit the paired Nano pilot."""
import itertools
import json
from pathlib import Path

import numpy as np

D = Path(__file__).resolve().parent
data = np.genfromtxt(D / "opportunity.csv.gz", delimiter=",", names=True, dtype=int)
assert len(data) == 43200
rng = np.random.default_rng(61215)
boot = rng.integers(0, 900, (4000, 900))
def ci(x, idx):
    return [float(x.mean()), *np.quantile(x[idx].mean(axis=1), [.025, .975]).tolist()]

def by_color(turn, color):
    d = data[(data["turn"] == turn) & (data["mover"] == color)]
    d = np.sort(d, order=["seed", "pro", "lone"])
    assert np.all(d["pro"].reshape(900,3) == [0,0,1])
    assert np.all(np.ptp(d["seed"].reshape(900,3),axis=1) == 0)
    f = lambda k: (100 * d[k] / d["before"]).reshape(900,3)
    return np.stack([f("removed"),f("maximum"),f("same_size"),f("preserve_own"),
                     f("maximum")-f("removed"),100*(f("preserve_own")-f("removed") >= 5)],axis=0)

result = {}
for turn in range(4, 8):
    colors = [by_color(turn, c) for c in range(4)]
    for label, grp in zip(["blue","green","purple","yellow","all"],colors+[np.mean(colors,axis=0)]):
        cur = {}
        for key, g in zip(["observed","ceiling","equal_size_ceiling","equal_size_and_mobility_ceiling",
                           "unused_ceiling","extra_five_pp_available_pct"],grp):
            a, b = g[:,2], g[:,:2].mean(axis=1)
            cur[key] = dict(pro=float(a.mean()), pentobi=float(b.mean()), gap_95=ci(a-b,boot))
        result[f"{label}_{turn}"] = cur
        if label in ("blue","all") or turn == 4:
            print(label,turn,*[tuple(round(u,2) for u in (v["pro"],v["pentobi"],v["gap_95"][0])) for v in cur.values()])
(D/"opportunity.json").write_text(json.dumps(result,indent=2)+"\n")
# Every 6/6 split of each root's 12 matched replays. Select on one half, score on the other.
rows = list(map(json.loads,open(D/"paired.jsonl")))[:128]
assert len({row["seed"] for row in rows})==64
def margins(row):
    x = np.array(row["finals"],dtype=int)
    return 4*x[:,row["seat"]] - x.sum(axis=1)
diff = np.stack([margins(b)-margins(a) for a,b in zip(rows[::2],rows[1::2])])
assert diff.shape==(64,12)
idx = np.array(list(itertools.combinations(range(12),6)))
train_sum = diff[:,idx].sum(axis=2)
test_mean = (diff.sum(axis=1)[:,None]-train_sum)/18
gain = (test_mean * (train_sum>0)).mean(axis=1)
report = dict(roots=len(diff),splits=len(idx),switch_rate=float((train_sum>0).mean()),
              held_out_margin_gain_95=ci(gain,rng.integers(0,len(diff),(10000,len(diff)))))
print(report)
(D/"split_replay.json").write_text(json.dumps(report,indent=2)+"\n")
