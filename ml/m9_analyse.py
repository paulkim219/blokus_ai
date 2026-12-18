"""v5.6 M9 stage A analysis (research_paper/v56_m9_adaptive_search_plan.md).

Reads m9_trace output (one JSON line per Blokee decision; snaps at TARGETS × the standard budget) and reports:
  1. leader changes between budget checkpoints, by own move;
  2. how well root statistics at a checkpoint predict that the leader will still change (AUC);
  3. what stop rules save, against the existing early exit;
  4. where extra search changes the decision (agreement with the 8× reference by own move).
Usage: python ml/m9_analyse.py <trace.jsonl> [--json out.json]
"""
import argparse, json, math
from collections import defaultdict

import numpy as np

TARGETS = [j / 32 for j in range(1, 65)] + [3.0, 4.0, 6.0, 8.0]
IDX = {t: i for i, t in enumerate(TARGETS)}
CHECK = [0.25, 0.5, 0.75, 1.0, 2.0, 4.0, 8.0]
# snapshot fields
IT, LEAD, LV, LVAL, LPRI, SEC, SV, SVAL, RAW1, RAW2, OPEN = range(11)


def groups(own: int) -> str:
    return "3" if own <= 3 else "4-7" if own <= 7 else "8-11" if own <= 11 else "12+"


def load(path):
    out = []
    for line in open(path):
        d = json.loads(line)
        if d["snaps"]:
            d["S"] = np.array(d["snaps"], dtype=float)
            out.append(d)
    return out


def leader(d, t):
    return int(d["S"][IDX[t], LEAD])


def auc(score, label):
    score, label = np.asarray(score, float), np.asarray(label, bool)
    pos, neg = score[label], score[~label]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    order = np.argsort(np.concatenate([pos, neg]), kind="mergesort")
    ranks = np.empty(len(order)); ranks[order] = np.arange(1, len(order) + 1)
    allv = np.concatenate([pos, neg])  # average ties
    for v in np.unique(allv):
        m = allv == v
        if m.sum() > 1:
            ranks[m] = ranks[m].mean()
    return float((ranks[: len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def features(d, t):
    """Root statistics at checkpoint t (a fraction of the standard budget, on the 1/32 grid)."""
    S = d["S"]; i = IDX[t]; it = S[i, IT]
    lo = IDX.get(round(t * 0.75 * 32) / 32, 0)
    leads = S[lo : i + 1, LEAD]
    changes = int((leads[1:] != leads[:-1]).sum())
    # how long (fraction of t) the current leader has led, on the 1/32 grid
    k = i
    while k > 0 and S[k - 1, LEAD] == S[i, LEAD]:
        k -= 1
    since = 1.0 - (TARGETS[k] - 1 / 32) / t if k > 0 else 1.0
    return {
        "share": S[i, LV] / it,
        "gap": (S[i, RAW1] - S[i, RAW2]) / it,
        "valgap": S[i, LVAL] - S[i, SVAL],
        "prior": S[i, LPRI],
        "stable_changes": -changes,
        "since": since,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("trace"); ap.add_argument("--json")
    a = ap.parse_args()
    D = load(a.trace)
    R = {"decisions": len(D), "games": len({(d["seed"], d["lone"]) for d in D})}
    print(f"{R['decisions']} searched decisions from {R['games']} games")
    ident = [d for d in D if d["normal"]]
    R["identity"] = [sum(d["normal"][0] == leader(d, 1.0) for d in ident), len(ident)]
    print(f"identity (normal search == 1x snapshot): {R['identity'][0]}/{R['identity'][1]}")

    # 1 + 4: leader changes and agreement with references, by own-move group
    R["change"] = {}
    print("\n1/4. Share of decisions whose leader at checkpoint differs from the reference")
    hdr = "group     n   " + "  ".join(f"{c:>5g}x" for c in CHECK[:-1])
    for ref in (1.0, 2.0, 8.0):
        print(f"  vs the {ref:g}x leader\n  {hdr}")
        rows = {}
        for g in ["all", "3", "4-7", "8-11", "12+"]:
            sub = [d for d in D if g == "all" or groups(d["own"]) == g]
            if not sub:
                continue
            vals = [float(np.mean([leader(d, c) != leader(d, ref) for d in sub])) for c in CHECK[:-1]]
            rows[g] = {"n": len(sub), **{f"{c:g}x": v for c, v in zip(CHECK[:-1], vals)}}
            print(f"  {g:6s} {len(sub):5d}  " + "  ".join(f"{100*v:5.1f}%" for v in vals))
        R["change"][f"vs{ref:g}x"] = rows

    # time share by own move (iterations at 1x are the same per searched decision; use normal-search iterations if present)
    # 2: predictors of a later change, at 25/50/75%
    R["auc"] = {}
    print("\n2. AUC for 'the leader still changes by 1x' (higher = the feature flags stable positions; label = changed)")
    for c in (0.25, 0.5, 0.75):
        F = [features(d, c) for d in D]
        lab = [leader(d, c) != leader(d, 1.0) for d in D]
        lab8 = [leader(d, 1.0) != leader(d, 8.0) for d in D]
        row = {}
        for f in F[0]:
            s = [-x[f] for x in F]  # low share / gap / since => likely to change
            row[f] = {"to1x": auc(s, lab), "1x_vs_8x": auc(s, lab8)}
        R["auc"][f"{c:g}x"] = {"changed": float(np.mean(lab)), **row}
        print(f"  at {c:g}x (changed {100*np.mean(lab):.1f}%): " + ", ".join(f"{f} {row[f]['to1x']:.2f}" for f in row))

    # 3: stop rules vs the existing early exit
    print("\n3. Savings (share of the 1x iterations not spent) and decisions changed vs the 1x leader / agreement with 8x")
    base8 = float(np.mean([leader(d, 1.0) == leader(d, 8.0) for d in D]))
    print(f"  fixed 1x: agreement with 8x {100*base8:.1f}%")
    R["rules"] = {"fixed1x_agree8x": base8}
    # existing early exit: first grid point where runner-up cannot catch up with the remaining 1x iterations
    saved, changed = [], []
    for d in D:
        S = d["S"]; full = S[IDX[1.0], IT]; stop = full
        for i in range(IDX[1.0] + 1):
            if S[i, IT] >= 64 and S[i, RAW2] + (full - S[i, IT]) < S[i, RAW1]:
                stop = S[i, IT]; break
        saved.append(1 - stop / full)
    R["rules"]["early_exit_saved_grid"] = float(np.mean(saved))
    print(f"  existing early exit (on the 1/32 grid): saves {100*np.mean(saved):.1f}% of 1x iterations, same decision")
    if ident:
        norm = [1 - d["normal"][1] / d["scaled"] for d in ident]
        print(f"  existing early exit (actual, {len(ident)} identity searches): saves {100*np.mean(norm):.1f}%")
        R["rules"]["early_exit_saved_actual"] = float(np.mean(norm))
    # simple stop rule: stop at the first checkpoint c in {25,50,75%} where the leader has led since (1-q) of c and share >= s
    R["rules"]["stop"] = []
    for q in (0.5, 0.75):
        for s in (0.3, 0.4, 0.5, 0.6):
            sv, ch, ag = [], [], []
            for d in D:
                stop_t = 1.0
                for c in (0.25, 0.5, 0.75):
                    f = features(d, c)
                    if f["since"] >= q and f["share"] >= s:
                        stop_t = c; break
                sv.append(1 - stop_t); ch.append(leader(d, stop_t) != leader(d, 1.0)); ag.append(leader(d, stop_t) == leader(d, 8.0))
            r = {"since": q, "share": s, "saved": float(np.mean(sv)), "changed_vs_1x": float(np.mean(ch)), "agree8x": float(np.mean(ag))}
            R["rules"]["stop"].append(r)
            print(f"  stop if led since {q:.2f} of c and share >= {s:.1f}: saves {100*r['saved']:5.1f}%, "
                  f"changes {100*r['changed_vs_1x']:4.1f}% of decisions, agree 8x {100*r['agree8x']:.1f}%")
    if a.json:
        json.dump(R, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
