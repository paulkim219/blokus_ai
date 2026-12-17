"""v6 protocol 10 stage B: planning value of identification against real Pentobi (docs/V6_OPPONENT_REPLAY.md).

    python3 ml/v6_stage_b.py select <games.moves.jsonl> <first> <count> <out.txt>
    python3 ml/v6_stage_b.py jobs <plan.jsonl> <rep-from> <rep-to> <out-jobs.jsonl> [--first-decisions N]
    python3 ml/v6_stage_b.py analyse <plan.jsonl> <results.jsonl> <out.json> [--secondary plan-m4.jsonl ...]
                                     [--budget-hours 9] [--threads T]

select: held-out seeds (seed mod 3 = 2) in increasing order, seeds first .. first+count-1 of that list, all four
rotations (one "seed seat" line per game, for examples/v6_stage_b_plan.rs).

Planners, from one simulation table per decision (margin[candidate][assignment], examples/v6_stage_b_plan.rs):
  population: uniform over the six assignments;  history: posterior over assignments from the first five
  placements of every opponent seat (evidence);  oracle: the true assignment.
Each picks the candidate with the largest weighted mean margin (first on ties).

jobs: for every decision where the three planners do not all agree, one real-Pentobi continuation job per distinct
chosen move and rep (rep-from .. rep-to-1). Rep r of a decision uses the same Pentobi and Blokee seeds for every
move (common random numbers). --first-decisions N keeps only the first N such decisions (plan order).

analyse: unconditional gains per scheduled decision (agreements count 0), seed-block bootstrap; disagreement rates,
conditional gains, planning stability, variance components, continuation time and the power calculation.
"""
import json
import math
import random
import sys
from collections import defaultdict

import numpy as np

PERMS = [(0, 1, 2), (0, 2, 1), (1, 0, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0)]
PLANNERS = ["population", "history", "oracle"]
PAIRS = [("history", "population"), ("oracle", "population"), ("oracle", "history")]
M32 = 0xFFFFFFFF


def stream(seed, purpose, index):
    x = (seed ^ (purpose * 0x9E3779B9 & M32) ^ (index * 0x85EBCA6B & M32)) & M32
    x = ((x ^ (x >> 16)) * 0x7FEB352D) & M32
    x = ((x ^ (x >> 15)) * 0x846CA68B) & M32
    return x ^ (x >> 16)


def per_seat_seed(seed, seat):
    return seed ^ ((0x9E3779B9 * (seat + 1)) & M32)


def weights(row):
    ev = np.array(row["evidence"])
    joint = np.array([sum(ev[k, p[k]] for k in range(3)) for p in PERMS])
    joint = np.exp(joint - joint.max())
    oracle = np.zeros(6)
    oracle[row["true_perm"]] = 1.0
    return {"population": np.full(6, 1 / 6), "history": joint / joint.sum(), "oracle": oracle}


def choices(row, key="margin"):
    if len(row["candidates"]) < 2:
        return {p: row["candidates"][0] if row["candidates"] else None for p in PLANNERS}
    m = np.array(row[key])
    w = weights(row)
    return {p: row["candidates"][int(np.argmax(m @ w[p]))] for p in PLANNERS}


def read(path):
    return [json.loads(l) for l in open(path) if l.strip()]


def decision_id(row):
    return f"{row['seed']}:{row['seat']}"


def select(moves, first, count, out):
    seeds = sorted({json.loads(l)["seed"] for l in open(moves)})
    held = [s for s in seeds if s % 3 == 2][int(first):int(first) + int(count)]
    with open(out, "w") as f:
        for s in held:
            for seat in ["blue", "yellow", "purple", "green"]:
                f.write(f"{s} {seat}\n")
    print(f"{len(held)} held-out seeds {held[0]}..{held[-1]}, {4 * len(held)} games")


def jobs(plan, rep_from, rep_to, out, first=None):
    rows = [r for r in read(plan) if "skipped" not in r]
    n_dec = 0
    with open(out, "w") as f:
        for r in rows:
            c = choices(r)
            moves = sorted(set(c.values()))
            if len(moves) < 2:
                continue
            n_dec += 1
            if first is not None and n_dec > first:
                break
            hero = r["hero"]
            levels = [0 if s == hero else r["levels"][s] for s in range(4)]
            for rep in range(int(rep_from), int(rep_to)):
                base = stream(r["seed"], 31, rep + 100 * hero)
                job = {"levels": levels, "blokee_seed": stream(r["seed"], 32, rep + 100 * hero),
                       "pentobi_seeds": [per_seat_seed(base, s) for s in range(4)]}
                for mv in moves:
                    f.write(json.dumps({"id": f"{decision_id(r)}:{mv}:{rep}", "prefix": r_prefix(r) + [mv], **job}) + "\n")
    print(f"{n_dec} disagreeing decisions written (reps {rep_from}..{int(rep_to) - 1})")


_MOVES = {}


def r_prefix(row):
    if not _MOVES:
        for l in open(MOVES_LOG):
            g = json.loads(l)
            _MOVES[(g["seed"], g["seat"])] = g["moves"]
    return _MOVES[(row["seed"], row["seat"])][:row["ply"]]


MOVES_LOG = "tmp/v6-mixed/games.moves.jsonl"


def boot(per_seed, resamples):
    keys = sorted(per_seed)
    vals = sorted(float(np.mean([per_seed[s] for s in r])) for r in resamples)
    return {"mean": float(np.mean([per_seed[s] for s in keys])), "ci95": [vals[49], vals[1949]], "seeds": len(keys)}


def analyse(plan, results, out, secondary=(), budget_hours=9.0, threads=10):
    rows = [r for r in read(plan) if "skipped" not in r]
    res = defaultdict(dict)  # decision id -> move -> {rep: margin}
    secs = []
    for x in read(results):
        seed, seat, mv, rep = x["id"].split(":")
        res[f"{seed}:{seat}"].setdefault(int(mv), {})[int(rep)] = x["margin"]
        secs.append(x["seconds"])
    seeds = sorted({r["seed"] for r in rows})
    rng = random.Random(611)
    resamples = [rng.choices(seeds, k=len(seeds)) for _ in range(2000)]
    out_r = {"decisions": len(rows), "seed_blocks": len(seeds), "forced_or_single_candidate": sum(len(r["candidates"]) < 2 for r in rows),
             "archived_move_in_candidates": float(np.mean([r["archived_in_candidates"] for r in rows])),
             "short_history_decisions": sum(bool(r["short_history"]) for r in rows)}
    ch = {decision_id(r): choices(r) for r in rows}
    # History posterior quality at the decision.
    out_r["history_posterior_on_truth"] = float(np.mean([weights(r)["history"][r["true_perm"]] for r in rows]))
    out_r["history_map_correct"] = float(np.mean([int(np.argmax(weights(r)["history"])) == r["true_perm"] for r in rows]))
    # Planning stability: each planner's choice from the even draws vs the odd draws.
    stab = {}
    for p in PLANNERS:
        stab[p] = float(np.mean([choices(r, "margin_even")[p] == choices(r, "margin_odd")[p] for r in rows]))
    for a, b in PAIRS:
        stab[f"{a}_vs_{b}_disagreement_even_odd_agree"] = float(np.mean(
            [(choices(r, "margin_even")[a] != choices(r, "margin_even")[b]) == (choices(r, "margin_odd")[a] != choices(r, "margin_odd")[b]) for r in rows]))
    out_r["planning_stability_half_draws"] = stab
    out_r["any_disagreement_rate"] = float(np.mean([len(set(c.values())) > 1 for c in ch.values()]))
    out_r["distinct_moves_when_disagreeing"] = float(np.mean([len(set(c.values())) for c in ch.values() if len(set(c.values())) > 1] or [0]))
    # Continuation time.
    out_r["continuation_seconds"] = {"mean": float(np.mean(secs)) if secs else None, "median": float(np.median(secs)) if secs else None, "count": len(secs)}

    pairs = {}
    for a, b in PAIRS:
        per_dec, cond, within, dmeans, creps, unpaired = {}, [], [], [], [], []
        missing = 0
        for r in rows:
            d = decision_id(r)
            ca, cb = ch[d][a], ch[d][b]
            if ca == cb:
                per_dec[d] = (r["seed"], 0.0)
                continue
            ya, yb = res.get(d, {}).get(ca, {}), res.get(d, {}).get(cb, {})
            reps = sorted(set(ya) & set(yb))
            if not reps:
                missing += 1
                continue
            diffs = np.array([ya[k] - yb[k] for k in reps])
            per_dec[d] = (r["seed"], float(diffs.mean()))
            cond.append(float(diffs.mean()))
            dmeans.append(float(diffs.mean()))
            creps.append(len(reps))
            if len(reps) > 1:
                within.append(float(diffs.var(ddof=1)))
                unpaired.append(float(np.var([ya[k] for k in reps], ddof=1) + np.var([yb[k] for k in reps], ddof=1)))
        by_seed = defaultdict(list)
        for s, v in per_dec.values():
            by_seed[s].append(v)
        per_seed = {s: float(np.mean(v)) for s, v in by_seed.items()}
        q = float(np.mean([ch[decision_id(r)][a] != ch[decision_id(r)][b] for r in rows]))
        sw2 = float(np.mean(within)) if within else float("nan")
        var_means = float(np.var(dmeans, ddof=1)) if len(dmeans) > 1 else float("nan")
        sb2 = var_means - float(np.mean([sw2 / c for c in creps])) if creps else float("nan")
        pairs[f"{a}_minus_{b}"] = {
            "unconditional_per_scheduled_decision": boot(per_seed, resamples) if per_seed else None,
            "disagreement_rate": q, "disagreements_replayed": len(cond), "missing": missing,
            "conditional_mean": float(np.mean(cond)) if cond else None,
            "conditional_sd_of_decision_means": math.sqrt(var_means) if var_means == var_means else None,
            "within_position_variance": sw2, "between_position_variance": sb2,
            "unpaired_variance_sum": float(np.mean(unpaired)) if unpaired else None,
            "reps_per_disagreement": float(np.mean(creps)) if creps else None,
        }
    out_r["pairs"] = pairs
    # Subset with more continuations: within-position variance by rep count.
    sub = {}
    for a, b in PAIRS[:2]:
        v4, v16, n = [], [], 0
        for r in rows:
            d = decision_id(r)
            ca, cb = ch[d][a], ch[d][b]
            if ca == cb:
                continue
            ya, yb = res.get(d, {}).get(ca, {}), res.get(d, {}).get(cb, {})
            reps = sorted(set(ya) & set(yb))
            if len(reps) >= 16:
                diffs = np.array([ya[k] - yb[k] for k in reps[:16]])
                v16.append(float(diffs.var(ddof=1)))
                v4.append(float(np.mean([diffs[i:i + 4].var(ddof=1) for i in range(0, 16, 4)])))
                n += 1
        sub[f"{a}_minus_{b}"] = {"decisions": n, "within_variance_from_4_rep_blocks": float(np.mean(v4)) if v4 else None,
                                 "within_variance_from_16_reps": float(np.mean(v16)) if v16 else None}
    out_r["extended_subset"] = sub
    # Secondary: planning-only disagreement rates at other own moves.
    secr = {}
    for path in secondary:
        rs = [r for r in read(path) if "skipped" not in r]
        if not rs:
            continue
        cs = [choices(r) for r in rs]
        secr[str(rs[0]["own_move"])] = {"decisions": len(rs), **{f"{a}_vs_{b}": float(np.mean([c[a] != c[b] for c in cs])) for a, b in PAIRS},
                                        "history_posterior_on_truth": float(np.mean([weights(r)["history"][r["true_perm"]] for r in rs]))}
    out_r["secondary_planning_disagreement_by_own_move"] = secr
    out_r["power"] = power(out_r, budget_hours, threads, rows)
    print(json.dumps(out_r, indent=1))
    json.dump(out_r, open(out, "w"), indent=1)


def power(r, budget_hours, threads, rows):
    """SE of the unconditional gain for N positions and C continuations per disagreeing move, within the budget.

    Var(X) per scheduled decision = q (sb2 + mu^2) - q^2 mu^2 + q sw2 / C, X = 1[disagree] x mean paired diff.
    Cost per position = planning seconds / threads + P(any disagreement) x distinct moves x C x continuation seconds / threads.
    Ignores clustering within seed blocks (reported separately) and the cost of new games beyond the archive.
    """
    t_cont = r["continuation_seconds"]["mean"]
    if not t_cont:
        return None
    t_plan = float(np.mean([x["seconds"] for x in rows]))
    q_any, m = r["any_disagreement_rate"], r["distinct_moves_when_disagreeing"]
    budget = budget_hours * 3600 * threads
    outp = {"assumptions": {"budget_hours": budget_hours, "threads": threads, "continuation_seconds": t_cont,
                            "planning_seconds_per_position": t_plan, "any_disagreement_rate": q_any, "distinct_moves": m}}
    for name, p in r["pairs"].items():
        if p["within_position_variance"] != p["within_position_variance"] or p["conditional_mean"] is None:
            continue
        q, mu, sw2 = p["disagreement_rate"], p["conditional_mean"], p["within_position_variance"]
        sb2 = max(p["between_position_variance"], 0.0)
        grid = []
        for c in [1, 2, 4, 8, 16]:
            cost = t_plan + q_any * m * c * t_cont
            n = int(budget / cost)
            var = q * (sb2 + mu * mu) - (q * mu) ** 2 + q * sw2 / c
            se = math.sqrt(var / n)
            # Same with the true effect set to zero (null-hypothesis SE, for the detectable effect).
            var0 = q * sb2 + q * sw2 / c
            grid.append({"continuations": c, "positions": n, "se": se, "se_null": math.sqrt(var0 / n),
                         "mde80": 2.8 * math.sqrt(var0 / n)})
        outp[name] = grid
    return outp


def ceiling(plans, out):
    """In-simulator value of each planner (descriptive): choose on the even draws, score on the odd draws under the
    true assignment, and the reverse; average the two. Gains per scheduled decision, seed-block bootstrap."""
    r_out = {}
    for path in plans:
        rows = [r for r in read(path) if "skipped" not in r]
        seeds = sorted({r["seed"] for r in rows})
        rng = random.Random(611)
        resamples = [rng.choices(seeds, k=len(seeds)) for _ in range(2000)]
        gains = {f"{a}_minus_{b}": defaultdict(list) for a, b in PAIRS}
        for r in rows:
            w = weights(r)
            halves = (np.array(r["margin_even"]), np.array(r["margin_odd"]))
            for pick_h, score_h in ((0, 1), (1, 0)):
                pick = {p: int(np.argmax(halves[pick_h] @ w[p])) for p in PLANNERS}
                val = {p: float(halves[score_h][pick[p]] @ w["oracle"]) for p in PLANNERS}
                for a, b in PAIRS:
                    gains[f"{a}_minus_{b}"][r["seed"]].append((val[a] - val[b]) / 2)
        res = {}
        for k, g in gains.items():
            per_seed = {s: float(np.sum(v) / (len(v) / 2)) for s, v in g.items()}
            res[k] = boot(per_seed, resamples)
        m = [np.sort(np.array(r["margin"]) @ weights(r)["oracle"])[::-1] for r in rows]
        res["top_two_gap_true_assignment"] = float(np.mean([x[0] - x[1] for x in m]))
        res["best_minus_worst_candidate_true_assignment"] = float(np.mean([x[0] - x[-1] for x in m]))
        res["draws"] = rows[0]["draws"]
        r_out[path] = res
    print(json.dumps(r_out, indent=1))
    json.dump(r_out, open(out, "w"), indent=1)


if __name__ == "__main__":
    cmd, *a = sys.argv[1:]
    if cmd == "ceiling":
        ceiling(a[:-1], a[-1])
        sys.exit()
    opt = lambda name, default: a[a.index(name) + 1] if name in a else default
    if cmd == "select":
        select(*a[:4])
    elif cmd == "jobs":
        f = opt("--first-decisions", None)
        jobs(*a[:4], first=int(f) if f else None)
    elif cmd == "analyse":
        sec = []
        if "--secondary" in a:
            i = a.index("--secondary") + 1
            while i < len(a) and not a[i].startswith("--"):
                sec.append(a[i])
                i += 1
        analyse(*a[:3], secondary=sec, budget_hours=float(opt("--budget-hours", 9)), threads=int(opt("--threads", 10)))
