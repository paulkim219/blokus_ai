"""v5.6 M9 stage B: adaptive stop rules at equal cost, simulated on m9_trace output.

Rule (one per family/tmin/tmax): search in 1/32 steps of the standard budget N (then 3x, 4x); stop at the first checkpoint
where either
  - the existing early exit fires, generalised to the larger cap: runner-up raw visits + (tmax*N - iterations) < leader's, or
  - t >= tmin and the leader's lead is large: (raw1 - raw2) / iterations >= theta   ("frac")
                                         or (raw1 - raw2) / sqrt(iterations) >= theta ("z");
otherwise stop at tmax. The decision is the leader at the stop.
theta is set so the mean cost equals the incumbent's (fixed 1x budget with the early exit). Cost is either iterations
or estimated time (iterations x ms per iteration by own move, from the archived games of the same seeds).
Score: agreement with the 8x leader. Incumbent frontier: the early exit at budget s, for s on the grid; a rule's
"equivalent budget" is the s at which the frontier reaches the rule's agreement, converted to the cost ratio.

Usage: python ml/m9_stageb.py <trace.jsonl> <timing.jsonl> [--freeze rule.json] [--apply rule.json] [--json out.json]
"""
import argparse, json, math
from collections import defaultdict

import numpy as np

TARGETS = np.array([j / 32 for j in range(1, 65)] + [3.0, 4.0, 6.0, 8.0])
IT, LEAD, RAW1, RAW2 = 0, 1, 8, 9
REF = 67  # 8x
CAPS = [1.5, 2.0, 3.0, 4.0]
TMINS = [0.25, 0.5]
FAMILIES = ["frac", "z"]


def load(path, timing):
    D = [json.loads(l) for l in open(path)]
    D = [d for d in D if d["snaps"]]
    ms = defaultdict(list)
    seeds = {d["seed"] for d in D}
    for l in open(timing):
        t = json.loads(l)
        if t["seed"] in seeds:
            for i, m in enumerate(t["blokeeMs"]):
                if m > 0:
                    ms[i].append(m)
    S = np.array([d["snaps"] for d in D], float)  # [n, 68, 11]
    own = np.array([d["own"] for d in D])
    seed = np.array([d["seed"] for d in D])
    N = np.array([d["scaled"] for d in D], float)
    return S, own, seed, N, ms


def per_iter_ms(S, own, N, ms):
    """ms per iteration by own move: archived mean ms / mean iterations of the incumbent (early exit at 1x)."""
    stop = incumbent_stop(S, N, 1.0)
    its = S[np.arange(len(S)), stop, IT]
    w = np.zeros(len(S))
    for o in np.unique(own):
        m = own == o
        w[m] = np.mean(ms[int(o)]) / its[m].mean() if ms.get(int(o)) else 0.0
    return w


def grid_upto(s):
    return np.where(TARGETS <= s + 1e-9)[0]


def incumbent_stop(S, N, s):
    """Grid index where the early exit at budget s*N stops (or the index of s)."""
    idx = grid_upto(s)
    it, r1, r2 = S[:, idx, IT], S[:, idx, RAW1], S[:, idx, RAW2]
    fire = (it >= 64) & (r2 + (s * N[:, None] - it) < r1)
    fire[:, -1] = True
    return idx[np.argmax(fire, axis=1)]


def rule_stop(S, N, family, tmin, tmax, theta):
    idx = grid_upto(tmax)
    it, r1, r2 = S[:, idx, IT], S[:, idx, RAW1], S[:, idx, RAW2]
    fire = (it >= 64) & (r2 + (tmax * N[:, None] - it) < r1)
    stat = (r1 - r2) / (it if family == "frac" else np.sqrt(it))
    fire |= (TARGETS[idx] >= tmin - 1e-9)[None, :] & (stat >= theta)
    fire[:, -1] = True
    return idx[np.argmax(fire, axis=1)]


def stop_for(rule, S, N, own):
    """Grid stop index for a frozen rule; family "schedule" = fixed budgets (early exit kept): a for own <= k, b after."""
    if rule["family"] == "schedule":
        early = own <= rule["k"]
        return np.where(early, incumbent_stop(S, N, rule["a"]), incumbent_stop(S, N, rule["b"]))
    return rule_stop(S, N, rule["family"], rule["tmin"], rule["tmax"], rule["theta"])


def outcome(S, stop, w):
    rows = np.arange(len(S))
    agree = S[rows, stop, LEAD] == S[:, REF, LEAD]
    it = S[rows, stop, IT]
    return agree, it, it * w


def calibrate(S, N, w, family, tmin, tmax, target, cost):
    """Smallest-cost-matching theta (bisection; cost rises with theta)."""
    lo, hi = 0.0, 1.0 if family == "frac" else 200.0
    for _ in range(50):
        mid = (lo + hi) / 2
        c = outcome(S, rule_stop(S, N, family, tmin, tmax, mid), w)[2 if cost == "time" else 1].mean()
        lo, hi = (mid, hi) if c < target else (lo, mid)
    return lo


def frontier(S, N, w, cost):
    pts = []
    for s in list(TARGETS[15:64]) + [3.0, 4.0]:  # 0.5x .. 4x
        a, it, tm = outcome(S, incumbent_stop(S, N, s), w)
        pts.append((float(s), float(a.mean()), float((tm if cost == "time" else it).mean())))
    return pts


def equivalent(front, agree, base_cost):
    """Cost ratio at which the incumbent frontier reaches `agree` (log-linear interpolation in cost)."""
    for (s0, a0, c0), (s1, a1, c1) in zip(front, front[1:]):
        if a0 <= agree <= a1 and a1 > a0:
            f = (agree - a0) / (a1 - a0)
            return math.exp(math.log(c0) + f * (math.log(c1) - math.log(c0))) / base_cost
    return float("nan") if agree > front[-1][1] else front[0][2] / base_cost


def search_configs(S, N, w, cost, target):
    out = []
    for fam in FAMILIES:
        for tmin in TMINS:
            for tmax in CAPS:
                th = calibrate(S, N, w, fam, tmin, tmax, target, cost)
                a, it, tm = outcome(S, rule_stop(S, N, fam, tmin, tmax, th), w)
                out.append({"family": fam, "tmin": tmin, "tmax": tmax, "theta": th, "agree8x": float(a.mean()),
                            "cost": float((tm if cost == "time" else it).mean())})
    return out


def boot_diff(x, y, seed, reps=2000):
    """Paired difference of means, resampling seeds."""
    us = np.unique(seed)
    gi = [np.where(seed == u)[0] for u in us]
    rng = np.random.default_rng(0)
    d = []
    for _ in range(reps):
        pick = np.concatenate([gi[k] for k in rng.integers(0, len(us), len(us))])
        d.append(x[pick].mean() - y[pick].mean())
    return float(x.mean() - y.mean()), float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))


def report(S, own, seed, N, w, rule, cost, label):
    """Apply one fixed rule (with its theta) and compare with the incumbent on these decisions."""
    inc = incumbent_stop(S, N, 1.0)
    a0, it0, tm0 = outcome(S, inc, w)
    st = stop_for(rule, S, N, own)
    a1, it1, tm1 = outcome(S, st, w)
    c0, c1 = (tm0, tm1) if cost == "time" else (it0, it1)
    front = frontier(S, N, w, cost)
    eq = equivalent(front, a1.mean(), c0.mean())
    diff = boot_diff(a1.astype(float), a0.astype(float), seed)
    rows = np.arange(len(S))
    changed = float(np.mean(S[rows, st, LEAD] != S[rows, inc, LEAD]))
    r = {"label": label, "decisions": len(S), "incumbent_agree8x": float(a0.mean()), "rule_agree8x": float(a1.mean()),
         "diff": diff, "cost_ratio": float(c1.mean() / c0.mean()), "iter_ratio": float(it1.mean() / it0.mean()),
         "time_ratio": float(tm1.mean() / tm0.mean()), "equivalent_cost_ratio": eq,
         "equivalent_points": 0.55 * math.log2(eq) if eq == eq and eq > 0 else float("nan"),
         "changed_vs_incumbent": changed, "by_own": {}}
    print(f"\n[{label}] {len(S)} decisions; rule " + " ".join(f"{k} {v:.5g}" if isinstance(v, float) else f"{k} {v}"
                                                                for k, v in rule.items() if k not in ("agree8x", "cost")))
    print(f"  agreement with 8x: incumbent {100*a0.mean():.1f}%, rule {100*a1.mean():.1f}%, "
          f"diff {100*diff[0]:+.1f} pp [{100*diff[1]:+.1f}, {100*diff[2]:+.1f}] (seed bootstrap)")
    print(f"  cost vs incumbent: iterations x{r['iter_ratio']:.3f}, time x{r['time_ratio']:.3f}; "
          f"decisions changed {100*changed:.1f}%")
    print(f"  incumbent frontier reaches the rule's agreement at x{eq:.2f} {cost} "
          f"(~{r['equivalent_points']:+.2f} points at 0.55/doubling)")
    for g, m in [("3", own <= 3), ("4-7", (own >= 4) & (own <= 7)), ("8-11", (own >= 8) & (own <= 11)), ("12+", own >= 12)]:
        r["by_own"][g] = {"n": int(m.sum()), "inc": float(a0[m].mean()), "rule": float(a1[m].mean()),
                          "iter_share": float(it1[m].sum() / it0[m].sum()), "time_share": float(tm1[m].sum() / tm0[m].sum())}
        print(f"    own {g:5s} n {m.sum():5d}: agree {100*a0[m].mean():5.1f}% -> {100*a1[m].mean():5.1f}%, "
              f"iterations x{r['by_own'][g]['iter_share']:.2f}, time x{r['by_own'][g]['time_share']:.2f}")
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("trace"); ap.add_argument("timing")
    ap.add_argument("--cost", choices=["time", "iterations"], default="time")
    ap.add_argument("--freeze"); ap.add_argument("--apply"); ap.add_argument("--json")
    a = ap.parse_args()
    S, own, seed, N, ms = load(a.trace, a.timing)
    w = per_iter_ms(S, own, N, ms)
    R = {"cost": a.cost}
    if a.apply:
        spec = json.load(open(a.apply))
        for name, rule in spec["rules"].items():
            R[name] = report(S, own, seed, N, w, rule, rule.get("cost", a.cost), f"{a.trace}: {name}")
        if a.json:
            json.dump(R, open(a.json, "w"), indent=1)
        return

    inc = incumbent_stop(S, N, 1.0)
    a0, it0, tm0 = outcome(S, inc, w)
    target = (tm0 if a.cost == "time" else it0).mean()
    front = frontier(S, N, w, a.cost)
    R["frontier"] = front
    print(f"{len(S)} decisions, {len(np.unique(seed))} seeds; cost = {a.cost}")
    print("incumbent frontier (early exit at budget s): " +
          ", ".join(f"{s:g}x {100*ag:.1f}% (cost x{c/target:.2f})" for s, ag, c in front if s in (0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0)))

    cfgs = search_configs(S, N, w, a.cost, target)
    R["configs"] = cfgs
    print("\nconfigs at equal mean cost (full development set):")
    for c in sorted(cfgs, key=lambda c: -c["agree8x"]):
        print(f"  {c['family']:4s} tmin {c['tmin']:.2f} tmax {c['tmax']:.1f} theta {c['theta']:.4g}: agree 8x {100*c['agree8x']:.1f}%")

    # 5-fold cross-validation by seed: choose config and theta on 4 folds, score the 5th
    us = np.unique(seed)
    folds = np.array_split(us, 5)
    cv_a1, cv_a0, cv_c1, cv_c0, cv_seed = [], [], [], [], []
    picks = []
    for f in folds:
        te = np.isin(seed, f); tr = ~te
        a0tr, it0tr, tm0tr = outcome(S[tr], incumbent_stop(S[tr], N[tr], 1.0), w[tr])
        tg = (tm0tr if a.cost == "time" else it0tr).mean()
        best = max(search_configs(S[tr], N[tr], w[tr], a.cost, tg), key=lambda c: c["agree8x"])
        picks.append(best)
        st = rule_stop(S[te], N[te], best["family"], best["tmin"], best["tmax"], best["theta"])
        a1, it1, tm1 = outcome(S[te], st, w[te])
        b0, bit0, btm0 = outcome(S[te], incumbent_stop(S[te], N[te], 1.0), w[te])
        cv_a1.append(a1); cv_a0.append(b0); cv_seed.append(seed[te])
        cv_c1.append(tm1 if a.cost == "time" else it1); cv_c0.append(btm0 if a.cost == "time" else bit0)
    A1, A0, SD = np.concatenate(cv_a1), np.concatenate(cv_a0), np.concatenate(cv_seed)
    C1, C0 = np.concatenate(cv_c1), np.concatenate(cv_c0)
    d = boot_diff(A1.astype(float), A0.astype(float), SD)
    R["cv"] = {"picks": picks, "diff": d, "cost_ratio": float(C1.mean() / C0.mean())}
    print(f"\n5-fold CV by seed: picks " + "; ".join(f"{p['family']} {p['tmin']}/{p['tmax']}" for p in picks))
    print(f"  CV agreement gain {100*d[0]:+.1f} pp [{100*d[1]:+.1f}, {100*d[2]:+.1f}], cost x{C1.mean()/C0.mean():.3f}")

    best = max(cfgs, key=lambda c: c["agree8x"])
    best = {**best, "cost": a.cost}
    R["dev"] = report(S, own, seed, N, w, best, a.cost, "development set, selected rule (in-sample)")
    if a.freeze:
        json.dump(best, open(a.freeze, "w"), indent=1)
        print(f"\nfrozen rule -> {a.freeze}")
    if a.json:
        json.dump(R, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
