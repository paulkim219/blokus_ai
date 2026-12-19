"""v5.6 M11: is a search change better than spending the same time on more v5.5e-pro search?

Inputs: an m9_check run (a = unchanged v5.5e-pro, b = candidate, same positions and rng, timed back to back) and the
m9_trace of the same decisions. For the incumbent, agreement with the reference (the 8x leader) at budget s comes from
the trace (exact: the engine at budget s stops where the trace's early exit at s does); its time at budget s is
iterations x the measured ms per iteration of `a` by own move. The candidate's agreement and time are measured.

Equivalent compute = (incumbent time needed to reach the candidate's agreement) / (candidate's time), both relative to
the incumbent at 1x. Above 1: the change beats extending v5.5e-pro's search. Seed-bootstrap CI (2,000 resamples).
Points at M8's rate: 0.55 x log2(equivalent compute).

Shared-prefix bias: with the default reference, the incumbent's searches are prefixes of the reference search (same
rng), so any change that alters the search path loses agreement for that reason alone. --ref takes the 8x leader from a
trace on another rng stream (m9_trace with M9_PURPOSE), independent of both the incumbent and the candidate.

Usage: python ml/m11_eval.py <trace.jsonl> <check.jsonl> [<check.jsonl> ...] [--ref trace32.jsonl] [--json out.json]
"""
import argparse, json, math, os, sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import m9_stageb as m  # noqa: E402

BUDGETS = list(m.TARGETS[15:64]) + [3.0, 4.0]  # 0.5x .. 2x on the 1/32 grid, then 3x, 4x


def key(d):
    return (d["seed"], d["lone"], d["ply"])


def prepare(trace, check, ref_trace=None):
    C = {key(d): d for d in map(json.loads, open(check))}
    R = None
    if ref_trace:  # independent reference: Pentobi labels (m11_pentobi), or the 8x leader of a trace on another stream
        R = {}
        for d in map(json.loads, open(ref_trace)):
            if "pentobi" in d:
                if d["pentobi"] >= 0:
                    R[key(d)] = d["pentobi"]
            elif d["snaps"]:
                R[key(d)] = d["snaps"][m.REF][m.LEAD]
    T = [d for d in map(json.loads, open(trace)) if d["snaps"] and key(d) in C and (R is None or key(d) in R)]
    S = np.array([d["snaps"] for d in T], float)
    N = np.array([d["scaled"] for d in T], float)
    own = np.array([d["own"] for d in T])
    seed = np.array([d["seed"] for d in T])
    A = np.array([C[key(d)]["a"] for d in T], float)  # move, iterations, ms
    B = np.array([C[key(d)]["b"] for d in T], float)
    ref = S[:, m.REF, m.LEAD] if R is None else np.array([R[key(d)] for d in T], float)
    agree_s = np.stack([S[np.arange(len(T)), m.incumbent_stop(S, N, s), m.LEAD] == ref for s in BUDGETS])  # [budgets, n]
    iters_s = np.stack([S[np.arange(len(T)), m.incumbent_stop(S, N, s), m.IT] for s in BUDGETS])
    return dict(S=S, own=own, seed=seed, A=A, B=B, ref=ref, agree_s=agree_s, iters_s=iters_s, n=len(T))


def evaluate(P, idx):
    own, A, B = P["own"][idx], P["A"][idx], P["B"][idx]
    w = np.zeros(len(idx))
    for o in np.unique(own):
        k = own == o
        w[k] = A[k, 2].sum() / max(A[k, 1].sum(), 1.0)
    cost = (P["iters_s"][:, idx] * w).sum(axis=1)
    cost = cost / cost[BUDGETS.index(1.0)]
    agree = P["agree_s"][:, idx].mean(axis=1)
    a_agree = float(np.mean(A[:, 0] == P["ref"][idx]))
    b_agree = float(np.mean(B[:, 0] == P["ref"][idx]))
    b_cost = B[:, 2].sum() / A[:, 2].sum()
    eq = float("nan")
    for (a0, c0), (a1, c1) in zip(zip(agree, cost), zip(agree[1:], cost[1:])):
        if a0 <= b_agree <= a1 and a1 > a0:
            f = (b_agree - a0) / (a1 - a0)
            eq = math.exp(math.log(c0) + f * (math.log(c1) - math.log(c0))) / b_cost
            break
    # nan when the candidate's agreement is outside the incumbent's 0.5x-4x range
    return {"a_agree": a_agree, "b_agree": b_agree, "time": float(b_cost), "equiv": eq,
            "iters": float(B[:, 1].sum() / A[:, 1].sum())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("trace"); ap.add_argument("checks", nargs="+"); ap.add_argument("--json")
    ap.add_argument("--ref", help="Pentobi labels, or a trace on another rng stream whose 8x leader is the reference "
                                  "(default: the trace's own)")
    a = ap.parse_args()
    out = {}
    for chk in a.checks:
        P = prepare(a.trace, chk, a.ref)
        allidx = np.arange(P["n"])
        r = evaluate(P, allidx)
        us = np.unique(P["seed"]); gi = [np.where(P["seed"] == u)[0] for u in us]
        rng = np.random.default_rng(0)
        eqs, dif = [], []
        for _ in range(2000):
            idx = np.concatenate([gi[k] for k in rng.integers(0, len(us), len(us))])
            e = evaluate(P, idx)
            eqs.append(e["equiv"]); dif.append(e["b_agree"] - e["a_agree"])
        eqs = np.array(eqs)
        lo, hi = np.nanpercentile(eqs, [2.5, 97.5]) if np.isfinite(eqs).mean() > 0.9 else (float("nan"), float("nan"))
        r.update({"equiv_ci": [float(lo), float(hi)], "agree_diff_ci": [float(np.percentile(dif, 2.5)), float(np.percentile(dif, 97.5))],
                  "n": P["n"], "equiv_finite_share": float(np.isfinite(eqs).mean())})
        pts = 0.55 * math.log2(r["equiv"]) if r["equiv"] and r["equiv"] > 0 else float("nan")
        name = os.path.basename(chk).replace(".jsonl", "")
        out[name] = r
        print(f"{name:28s} n {P['n']:5d}  agree 8x {100*r['a_agree']:.1f} -> {100*r['b_agree']:.1f}% "
              f"[{100*r['agree_diff_ci'][0]:+.1f}, {100*r['agree_diff_ci'][1]:+.1f}]  time x{r['time']:.3f} (iters x{r['iters']:.3f})  "
              f"equivalent compute x{r['equiv']:.2f} [{lo:.2f}, {hi:.2f}]  ~{pts:+.2f} pts")
    if a.json:
        json.dump(out, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
