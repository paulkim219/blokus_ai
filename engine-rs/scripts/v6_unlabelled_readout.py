#!/usr/bin/env python3
"""Protocol-8 read-out (docs/V6_OPPONENT_REPLAY.md): four-fit averages paired across runs.

    python3 v6_unlabelled_readout.py <dir>      # <dir>/run-{U1..U4,L1..L4,U1-low}, <dir>/U*.json.meta.json

A planner's value on a decision is the scoring value of the move it picks (own scope, 128 draws). Scoring
draws and true policies are shared, so a move has the same value in every run; this is checked on every
shared candidate and any mismatch stops the read-out.
"""
import glob
import json
import os
import random
import statistics
import sys

from v6_replay_followup import choices

FITS = ["U1", "U2", "U3", "U4", "L1", "L2", "L3", "L4", "U1-low"]
ORDER = ["l7-imitation", "next-seat-response", "edge-preservation"]


def load(path):
    rows = {}
    for f in glob.glob(os.path.join(path, "seed-*.json")):
        for r in json.load(open(f)):
            rows[(r["seed"], r["hero"])] = r
    return rows


def value(row, arm):
    i = choices(row, arm, 1)["own"]
    return 0.0 if i is None else row["evaluation"][i]


def boot(per_decision, keys):
    blocks = {}
    for k in keys:
        blocks.setdefault(k[0], []).append(per_decision[k])
    x = [statistics.mean(v) for v in blocks.values()]
    rng = random.Random(611)
    b = sorted(statistics.mean(rng.choices(x, k=len(x))) for _ in range(2000))
    return {"mean": statistics.mean(x), "ci95": [b[49], b[1949]], "seed_blocks": len(x)}


def main(d):
    runs = {f: load(os.path.join(d, f"run-{f}")) for f in FITS if os.path.isdir(os.path.join(d, f"run-{f}"))}
    keys = sorted(runs["U1"])
    for f, r in runs.items():
        if sorted(r) != keys:
            raise SystemExit(f"run {f} has different decisions")
    mismatches = 0
    shared = 0
    for k in keys:
        ref = dict(zip(runs["U1"][k]["pool"], runs["U1"][k]["evaluation"]))
        for f in runs:
            for m, v in zip(runs[f][k]["pool"], runs[f][k]["evaluation"]):
                if m in ref:
                    shared += 1
                    mismatches += abs(ref[m] - v) > 1e-9
    if mismatches:
        raise SystemExit(f"{mismatches} cross-run value mismatches")
    V = {f: {k: {a: value(r[k], a) for a in r[k]["planning"]} for k in keys} for f, r in runs.items()}

    def avg(fn, fits):
        return {k: statistics.mean(fn(f, k) for f in fits) for k in keys}

    adv = lambda f, k: V[f][k]["learned_history"] - V[f][k]["learned_population"]
    U, L = ["U1", "U2", "U3", "U4"], ["L1", "L2", "L3", "L4"]
    out = {"cross_run_check": {"shared_candidates_compared": shared, "mismatches": 0}}
    out["primary_unlabelled_history_advantage_avg"] = boot(avg(adv, U), keys)
    out["secondary_cost_of_removing_labels_avg"] = boot(
        {k: statistics.mean(V[l][k]["learned_history"] - V[u][k]["learned_history"] for u, l in zip(U, L)) for k in keys}, keys)
    p = out["primary_unlabelled_history_advantage_avg"]
    lo, mean, hi = p["ci95"][0], p["mean"], p["ci95"][1]
    out["decision"] = ("strong pass" if lo > 0 and mean >= 0.020 else "pass" if lo > 0
                       else "fail" if hi < 0 else "inconclusive")
    out["labelled_history_advantage_avg"] = boot(avg(adv, L), keys)
    out["unlabelled_history_vs_population_avg"] = boot(
        avg(lambda f, k: V[f][k]["learned_history"] - V[f][k]["population"], U), keys)
    out["family_history_vs_unlabelled_history_avg"] = boot(
        avg(lambda f, k: V[f][k]["family_history"] - V[f][k]["learned_history"], U), keys)
    out["per_fit"] = {}
    for f in runs:
        s = json.load(open(os.path.join(d, f"run-{f}", "summary.json")))
        row = {"history_advantage": boot({k: adv(f, k) for k in keys}, keys),
               "history_vs_population": boot({k: V[f][k]["learned_history"] - V[f][k]["population"] for k in keys}, keys),
               "prediction_gain_nats_per_action": s["learned_prediction_gain_nats_per_action"],
               "lineup_identity": s["lineup_identity"]}
        meta_path = os.path.join(d, ("U1" if f == "U1-low" else f) + ".json.meta.json")
        if f.startswith("U") and os.path.exists(meta_path):
            meta = json.load(open(meta_path))
            m = meta["lowest" if f == "U1-low" else "selected"]
            mapping = m["true_policy_of_written_component"]
            row["agreement_with_true_labels"] = m["agreement_with_true_labels"]
            row["component_shares"] = m["component_shares"]
        else:
            mapping = [0, 1, 2]
        # Posterior mass on each opponent's actual policy, through the component -> policy mapping.
        mass = []
        for r in runs[f].values():
            for seat, pol in enumerate(r["policies"]):
                if seat != r["hero"]:
                    mass.append(sum(w for c, w in enumerate(r["learned_posterior"][seat]) if mapping[c] == ORDER.index(pol)))
        row["posterior_mass_on_actual"] = statistics.mean(mass)
        out["per_fit"][f] = row
    if "U1-low" in runs:
        out["u1_low_minus_u1_learned_history"] = boot({k: V["U1-low"][k]["learned_history"] - V["U1"][k]["learned_history"] for k in keys}, keys)
    out["restarts"] = {}
    for u in U:
        mp = os.path.join(d, f"{u}.json.meta.json")
        if os.path.exists(mp):
            meta = json.load(open(mp))
            out["restarts"][u] = [{k: r[k] for k in ("restart", "iterations", "final_loglik", "agreement_with_selected",
                                                     "agreement_with_true_labels", "likelihood_drops")} for r in meta["restarts"]]
    print(json.dumps(out, indent=1))
    json.dump(out, open(os.path.join(d, "readout.json"), "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1])
