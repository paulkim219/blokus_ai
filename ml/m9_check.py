"""v5.6 M9: compare m9_check output (engine searches, a = incumbent, b = adaptive rule) with the m9_trace simulation.

Usage: python ml/m9_check.py <check.jsonl> <trace.jsonl> <rules.json> [--json out.json]
"""
import argparse, json
from collections import defaultdict

import numpy as np

import m9_stageb as m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("check"); ap.add_argument("trace"); ap.add_argument("rules"); ap.add_argument("--json")
    a = ap.parse_args()
    C = {(d["seed"], d["lone"], d["ply"]): d for d in map(json.loads, open(a.check))}
    T = [d for d in map(json.loads, open(a.trace)) if d["snaps"]]
    rule = json.load(open(a.rules))["rules"]["primary"]
    S = np.array([d["snaps"] for d in T], float)
    N = np.array([d["scaled"] for d in T], float)
    own = np.array([d["own"] for d in T])
    sim = m.stop_for(rule, S, N, own)
    inc = m.incumbent_stop(S, N, 1.0)
    rows = np.arange(len(T))
    R = defaultdict(int)
    ms = defaultdict(lambda: [0.0, 0.0, 0, 0, 0])  # by own: ms a, ms b, n, agree8 a, agree8 b
    it_a, it_b, it_sim, it_inc = [], [], [], []
    for i, d in enumerate(T):
        c = C.get((d["seed"], d["lone"], d["ply"]))
        if c is None:
            R["missing"] += 1
            continue
        R["n"] += 1
        lead1 = int(S[i, m.IDX1, m.LEAD]) if hasattr(m, "IDX1") else int(S[i, 31, m.LEAD])
        R["a_eq_trace1x"] += c["a"][0] == lead1
        R["a_eq_inc_sim"] += c["a"][0] == int(S[i, inc[i], m.LEAD])
        R["b_eq_sim"] += c["b"][0] == int(S[i, sim[i], m.LEAD])
        ref = int(S[i, m.REF, m.LEAD])
        R["a_agree8x"] += c["a"][0] == ref
        R["b_agree8x"] += c["b"][0] == ref
        R["sim_agree8x"] += int(S[i, sim[i], m.LEAD]) == ref
        it_a.append(c["a"][1]); it_b.append(c["b"][1]); it_sim.append(S[i, sim[i], m.IT]); it_inc.append(S[i, inc[i], m.IT])
        g = "3" if d["own"] <= 3 else "4-7" if d["own"] <= 7 else "8-11" if d["own"] <= 11 else "12+"
        for k in (g, "all"):
            ms[k][0] += c["a"][2]; ms[k][1] += c["b"][2]; ms[k][2] += 1
            ms[k][3] += c["a"][0] == ref; ms[k][4] += c["b"][0] == ref
    n = R["n"]
    print(f"{n} decisions matched ({R['missing']} missing)")
    print(f"incumbent engine == trace 1x leader: {R['a_eq_trace1x']}/{n}; == simulated incumbent stop: {R['a_eq_inc_sim']}/{n}")
    print(f"adaptive engine == simulated primary rule: {R['b_eq_sim']}/{n}")
    print(f"agreement with 8x: incumbent engine {100*R['a_agree8x']/n:.1f}%, adaptive engine {100*R['b_agree8x']/n:.1f}% "
          f"(simulation {100*R['sim_agree8x']/n:.1f}%)")
    print(f"iterations: adaptive engine / incumbent engine x{np.sum(it_b)/np.sum(it_a):.3f} "
          f"(simulated x{np.sum(it_sim)/np.sum(it_inc):.3f}); incumbent engine / grid estimate x{np.sum(it_a)/np.sum(it_inc):.3f}")
    print("measured wall time (10 searches at once), adaptive / incumbent:")
    out = {k: v for k, v in R.items()}
    out["time"] = {}
    for k in ["all", "3", "4-7", "8-11", "12+"]:
        v = ms[k]
        out["time"][k] = {"ms_a": v[0] / v[2], "ms_b": v[1] / v[2], "ratio": v[1] / v[0], "n": v[2],
                          "agree8x_a": v[3] / v[2], "agree8x_b": v[4] / v[2]}
        print(f"  own {k:4s} n {v[2]:5d}: {v[0]/v[2]:7.1f} -> {v[1]/v[2]:7.1f} ms (x{v[1]/v[0]:.3f}); "
              f"agree 8x {100*v[3]/v[2]:.1f}% -> {100*v[4]/v[2]:.1f}%")
    out["iter_ratio"] = float(np.sum(it_b) / np.sum(it_a)); out["iter_ratio_sim"] = float(np.sum(it_sim) / np.sum(it_inc))
    if a.json:
        json.dump(out, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
