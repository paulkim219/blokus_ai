#!/usr/bin/env python3
"""Protocol-5 read-out: reproduction check against the archived protocol-4 records, the
lineup/oracle identity counts, the preregistered decision and the power calculation.

usage: v6_lineup_readout.py ARCHIVED_BLOCKS_JSONL_GZ CONTINUITY_DIR FRESH_DIR
"""
import gzip
import json
import math
import statistics
import sys
from pathlib import Path

import v6_replay_followup as followup

OLD_ARMS = followup.ARMS + ("population",)
TARGET = 0.05  # points per decision: half of protocol 4's oracle-vs-population gain
Z = 1.959964 + 0.841621  # two-sided 0.05, power 0.80


def load(directory):
    blocks = [json.loads(p.read_text()) for p in sorted(Path(directory).glob("seed-*.json"))]
    return sorted(blocks, key=lambda b: b[0]["seed"])


def reproduce(archived_path, blocks):
    old = {(r["seed"], r["hero"]): r for block in map(json.loads, gzip.open(archived_path, "rt")) for r in block}
    new = {(r["seed"], r["hero"]): r for block in blocks for r in block}
    if set(old) != set(new):
        raise SystemExit("continuity decisions differ from the archived set")
    compared = 0
    for key, o in old.items():
        n = new[key]
        if o["base"] != n["base"] or o["prefix"] != n["prefix"] or o["policies"] != n["policies"]:
            raise SystemExit(f"root differs at {key}")
        for arm in OLD_ARMS:
            if o["nominees"][arm] != n["nominees"][arm]:
                raise SystemExit(f"nominee differs at {key} {arm}")
        for i, mv in enumerate(o["pool"]):
            j = n["pool"].index(mv)
            if o["evaluation"][i] != n["evaluation"][j]:
                raise SystemExit(f"evaluation differs at {key} move {mv}")
            for arm in OLD_ARMS:
                for b in (0, 1):
                    if o["planning"][arm][b][i] != n["planning"][arm][b][j]:
                        raise SystemExit(f"planning differs at {key} {arm} budget {b} move {mv}")
            compared += 1
    return {"decisions": len(old), "candidates_compared": compared, "exact": True}


def per_block(blocks, key, budget_index):
    return [statistics.mean(followup.pairs(r, budget_index)[key][1] for r in block) for block in blocks]


def readout(blocks, label):
    summary = json.loads((Path(label) / "summary.json").read_text())
    high = summary["budgets"]["128"]
    primary, secondary = high["oracle_vs_lineup_own"], high["lineup_vs_population_own"]
    p_lo, s_lo = primary["seed_bootstrap_95"][0], secondary["seed_bootstrap_95"][0]
    if p_lo > 0:
        decision = "per-player adaptation" + (" (composition also contributes)" if s_lo > 0 else "")
    elif s_lo > 0:
        decision = "table-composition estimation"
    else:
        decision = "inconclusive"
    sd = statistics.stdev(per_block(blocks, "oracle_vs_lineup_own", 1))
    oracle_pop = high["oracle_vs_population_own"]["mean_paired_margin_gain"]
    out = {"seed_blocks": len(blocks), "lineup_identity": summary["lineup_identity"],
           "decision": decision,
           "sd_of_block_means_oracle_vs_lineup_128": sd,
           "blocks_for_0.05_at_80pct_power": math.ceil((Z * sd / TARGET) ** 2),
           "share_lineup_of_oracle_gain_descriptive": (
               high["lineup_vs_population_own"]["mean_paired_margin_gain"] / oracle_pop if oracle_pop else None)}
    for budget in ("32", "128"):
        b = summary["budgets"][budget]
        out[budget] = {k: {"mean": round(b[k]["mean_paired_margin_gain"], 4),
                           "ci95": [round(x, 4) for x in b[k]["seed_bootstrap_95"]],
                           "changed": b[k]["changed_decisions"]}
                       for k in ("oracle_vs_population_own", "oracle_vs_lineup_own", "lineup_vs_population_own",
                                 "lineup_vs_generic_own", "population_vs_generic_own", "exact_information_own",
                                 "oracle_vs_lineup_base", "lineup_vs_population_base")}
    return out


if __name__ == "__main__":
    archived, continuity, fresh = sys.argv[1:4]
    c_blocks, f_blocks = load(continuity), load(fresh)
    result = {"reproduction_of_protocol_4": reproduce(archived, c_blocks),
              "continuity_descriptive": readout(c_blocks, continuity),
              "fresh_deciding": readout(f_blocks, fresh)}
    print(json.dumps(result, indent=1))
