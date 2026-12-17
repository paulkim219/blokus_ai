"""v5.6 M7: a late-game copy of an H1/H4 cache, keeping only the records at the seat's own move >= --min-own-move.

    python3 ml/torch/m7_late_cache.py <in-cache> <out-cache> [--min-own-move 9]

Per-record arrays are subset (the policy CSR rebuilt), per-game arrays copied unchanged (so `game` indices, splits and
outcomes are those of the source games). meta.json gains `filter` and the new record count.
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h1_data import PER_GAME, PER_RECORD, load, save  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--min-own-move", type=int, default=9)
    a = ap.parse_args()
    c = load(a.src)
    keep = np.nonzero(c["own_moves"] >= a.min_own_move)[0]
    start = c["pol_start"]
    counts = start[keep + 1] - start[keep]
    sel = np.concatenate([np.arange(start[i], start[i + 1]) for i in keep]) if len(keep) else np.zeros(0, np.int64)
    out = {k: c[k][keep] for k in PER_RECORD if not k.startswith("pol_")}
    out["pol_start"] = np.concatenate([[0], np.cumsum(counts)]).astype(np.int64)
    out["pol_index"] = c["pol_index"][sel]
    out["pol_visits"] = c["pol_visits"][sel]
    for k in PER_GAME:
        out[k] = c[k]
    meta = json.load(open(os.path.join(a.src, "meta.json")))
    meta.update({"records": int(len(keep)), "policyEntries": int(len(sel)), "filter": f"own_moves >= {a.min_own_move} of {a.src}",
                 "sourceRecords": int(len(c["seat"]))})
    save(out, a.dst, meta)
    print(f"{a.dst}: {len(keep)} of {len(c['seat'])} records, {len(sel)} policy entries")


if __name__ == "__main__":
    main()
