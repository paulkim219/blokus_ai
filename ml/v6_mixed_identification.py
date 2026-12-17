"""v6 protocol 10 stage A: identifying L1/L4/L7 at one table from within-game history (docs/V6_OPPONENT_REPLAY.md).

    python3 ml/v6_mixed_identification.py <n11-dump> <games.moves.jsonl> <out.json> [--smoke]

<n11-dump> is the n11_features dump of <games.moves.jsonl> (the three Pentobi seats of every game). Levels per seat
come from the moves log. Held out: seed mod 3 = 2 (--smoke: seed mod 2 = 1, for checking the code only).
Models: seat-aware level models p_{l,c} and the seat-colour control S_c (n11 6-band logits).
"""
import csv
import itertools
import json
import os
import random
import sys
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n11_fit_prior import Dump  # noqa: E402
from p4_fit_prior import segment_softmax_stats  # noqa: E402
from v6_pentobi_discovery import BANDS, COLORS  # noqa: E402
from v6_search_prediction import fit  # noqa: E402

LEVELS = [1, 4, 7]
CHECKPOINTS = [3, 5, 8, 12]
PERMS = list(itertools.permutations(range(3)))
SMOKE = "--smoke" in sys.argv


def load(prefix, moves):
    d = Dump(prefix)
    recs = list(csv.DictReader(open(prefix + ".csv")))
    levels = {}
    for line in open(moves):
        g = json.loads(line)
        levels[(g["seed"], g["seat"])] = g["levels"]
    seed = np.array([int(r["seed"]) for r in recs])
    lone = [r["lone"] for r in recs]
    seat = np.array([int(r["seat"]) for r in recs])
    ply = np.array([int(r["ply"]) for r in recs])
    level = np.array([levels[(int(r["seed"]), r["lone"])][int(r["seat"])] for r in recs])
    assert set(level) == set(LEVELS), "every dumped seat must be a Pentobi level"
    test = (seed % 2 == 1) if SMOKE else (seed % 3 == 2)
    return d, seed, lone, seat, ply, level, test


def cell(args):
    prefix, moves, colour = args
    d, seed, lone, seat, ply, level, test = load(prefix, moves)
    out = {}
    for lo, hi in BANDS:
        band = (d.own >= lo) & (d.own < hi) & (seat == colour)
        groups = {"S": band & ~test, **{lv: band & ~test & (level == lv) for lv in LEVELS}}
        weights = {}
        for name, m in groups.items():
            if not m.any():  # only in smoke runs; reported
                print(f"colour {colour} band {lo}-{hi - 1} model {name}: no training decisions, zero weights", flush=True)
                weights[name] = np.zeros(d.static.shape[1] + d.rows["f"].shape[1])
                continue
            b = d.block(m)
            weights[name] = fit(b.X, b.starts, b.counts, b.label_rows)
        tm = band & test
        if not tm.any():
            continue
        b = d.block(tm)
        idx = np.nonzero(tm)[0]
        for name, w in weights.items():
            s = b.X @ w
            lse, _ = segment_softmax_stats(s, b.starts, b.counts)
            out[(name, lo)] = (idx, s[b.label_rows] - lse)
        print(f"colour {colour} band {lo}-{hi - 1} done", flush=True)
    return out


def lse(a, axis=-1):
    m = a.max(axis, keepdims=True)
    return (np.log(np.exp(a - m).sum(axis, keepdims=True)) + m).squeeze(axis)


def main(prefix, moves, out):
    d, seed, lone, seat, ply, level, test = load(prefix, moves)
    names = ["S"] + LEVELS
    ll = {n: np.full(len(seed), np.nan) for n in names}
    with Pool(4) as pool:
        for res in pool.map(cell, [(prefix, moves, c) for c in range(4)]):
            for (n, _), (idx, v) in res.items():
                ll[n][idx] = v
    t = np.nonzero(test)[0]
    assert all(np.isfinite(ll[n][t]).all() for n in names)
    L = np.stack([ll[lv] for lv in LEVELS], 1)  # [decisions, 3] log p under each level model (own colour)

    games = {}
    for i in t:
        games.setdefault((int(seed[i]), lone[i]), {}).setdefault(int(seat[i]), []).append(i)
    arms = ["S", "population", "history", "wrong_history", "oracle", "independent_history"]
    per = {n: {a: {} for a in arms} for n in CHECKPOINTS}
    log3 = np.log(3.0)
    for (sd, _), seats in games.items():
        order = sorted(seats)  # Pentobi seats in turn order
        if len(order) != 3:
            continue
        dec = {s: np.array(sorted(seats[s], key=lambda i: ply[i])) for s in order}
        for n in CHECKPOINTS:
            if min(len(dec[s]) for s in order) < n:
                continue
            ev = np.stack([L[dec[s][:n]].sum(0) for s in order])  # [seat, level]
            joint = np.array([sum(ev[k, p[k]] for k in range(3)) for p in PERMS])
            joint -= lse(joint)
            marg = np.full((3, 3), -np.inf)  # [seat, level] log marginal
            for j, p in enumerate(PERMS):
                for k in range(3):
                    marg[k, p[k]] = np.logaddexp(marg[k, p[k]], joint[j])
            indep = ev - lse(ev)[:, None]
            for k, s in enumerate(order):
                later = dec[s][n:]
                if len(later) == 0:
                    continue
                true = LEVELS.index(level[later[0]])
                vals = {
                    "S": ll["S"][later],
                    "population": lse(L[later]) - log3,
                    "history": lse(L[later] + marg[k]),
                    "wrong_history": lse(L[later] + marg[(k + 1) % 3]),
                    "oracle": L[later, true],
                    "independent_history": lse(L[later] + indep[k]),
                }
                for a, v in vals.items():
                    per[n][a].setdefault(sd, []).extend(v.tolist())
                    per[n].setdefault(f"{a}@L{LEVELS[true]}", {}).setdefault(sd, []).extend(v.tolist())

    seeds_all = sorted(set(per[CHECKPOINTS[0]]["population"]))
    rng = random.Random(611)
    resamples = [rng.choices(seeds_all, k=len(seeds_all)) for _ in range(2000)]

    def per_seed(a, b, cps):
        by = {}
        for n in cps:
            for s in per[n][a]:
                by.setdefault(s, []).append(np.mean(per[n][a][s]) - np.mean(per[n][b][s]))
        return {s: float(np.mean(v)) for s, v in by.items()}

    def summary(x):
        keys = [s for s in seeds_all if s in x]
        vals = sorted(float(np.mean([x[s] for s in r if s in x])) for r in resamples)
        return {"mean": float(np.mean([x[s] for s in keys])), "ci95": [vals[49], vals[1949]], "test_seeds": len(keys)}

    def diff(a, b, cps=CHECKPOINTS):
        return summary(per_seed(a, b, cps))

    def captured(cps):
        num, den = per_seed("history", "population", cps), per_seed("oracle", "population", cps)
        keys = [s for s in seeds_all if s in num]
        ratio = lambda ks: float(np.mean([num[s] for s in ks]) / np.mean([den[s] for s in ks]))
        vals = sorted(ratio([s for s in r if s in num]) for r in resamples)
        return {"fraction": ratio(keys), "ci95": [vals[49], vals[1949]]}

    comps = {"primary_history_minus_population": ("history", "population"),
             "control_history_minus_wrong_history": ("history", "wrong_history"),
             "control_history_minus_seat_colour": ("history", "S"),
             "oracle_minus_population": ("oracle", "population"),
             "population_minus_seat_colour": ("population", "S"),
             "oracle_minus_seat_colour": ("oracle", "S"),
             "independent_history_minus_population": ("independent_history", "population")}
    r = {"test_games": len(games), "comparisons": {k: diff(a, b) for k, (a, b) in comps.items()},
         "by_checkpoint": {k: {n: diff(a, b, [n]) for n in CHECKPOINTS} for k, (a, b) in comps.items()},
         "captured_fraction": {"all": captured(CHECKPOINTS), **{str(n): captured([n]) for n in CHECKPOINTS}},
         "scored_decisions_by_checkpoint": {n: sum(len(v) for v in per[n]["population"].values()) for n in CHECKPOINTS}}
    p = r["comparisons"]["primary_history_minus_population"]
    lows = [r["comparisons"][k]["ci95"][0] for k in ["primary_history_minus_population",
                                                       "control_history_minus_wrong_history",
                                                       "control_history_minus_seat_colour"]]
    frac5 = r["captured_fraction"]["5"]["fraction"]
    r["decision"] = ("fail" if min(lows) <= 0 else "pass" if p["mean"] >= 0.010 and frac5 >= 0.5 else "partial")
    # Descriptive, by level: history and oracle over population on that level's seats.
    r["by_level"] = {f"L{lv}": {"history_minus_population": diff(f"history@L{lv}", f"population@L{lv}"),
                               "oracle_minus_population": diff(f"oracle@L{lv}", f"population@L{lv}"),
                               "oracle_minus_seat_colour": diff(f"oracle@L{lv}", f"S@L{lv}")} for lv in LEVELS}
    r["smoke"] = SMOKE
    print(json.dumps(r, indent=1))
    json.dump(r, open(out, "w"), indent=1)


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--smoke"]
    main(*a[:3])
