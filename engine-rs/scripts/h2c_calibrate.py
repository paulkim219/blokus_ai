"""Hybrid H2c development steps (research_paper/v5_hybrid_preregistered.md, "H2c"): the root-prior arm R100 at nano
and lite with a secant/bisection calibration of `iterationScale` (H2b's multiplicative rule under-corrects when one
network call is a large share of the move). No game is played here.

    python3 engine-rs/scripts/h2c_calibrate.py <tier>      # tier: nano | lite

Uses H2b's arm definition (`h2b_calibrate.config`: rootBlend 1.0, teacher head, the committed v5.5e network) and its
positions (600 from tmp/h0/x1-l6a.moves.jsonl, own moves 3+, one thread, `examples/h2_cost.rs`).
1. Backend: the arm at the control's scale with CUDA and with the CPU provider (one thread); the lower arm ms wins.
2. Calibration, at most 10 rounds: round 0 at the control's scale; round 1 at scale / ratio; then the secant through
   the last two (scale, ratio) points toward ratio 1, replaced by the midpoint of the bracket (the largest scale
   measured with ratio < 1 and the smallest with ratio > 1) whenever it falls outside it; scales are kept at or above
   one iteration (1/300). Done when the ratio is within 0.97-1.03. Infeasible if a round at the minimum scale is still
   above 1.03; not converged after 10 rounds otherwise (both reported, the arm not run).
Writes tmp/h2c/configs/<arm>.json, tmp/h2c/dev/backend-<arm>.json, tmp/h2c/dev/calibration-<arm>.json and
tmp/h2c/arms-<tier>.json.
"""

from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import h2b_calibrate as b  # noqa: E402

b.COST = os.environ.get("H2_COST", "tmp/h2c/bin/h2_cost")
DEV = "tmp/h2c/dev"
MAX_ROUNDS = 10


def main(tier: str) -> None:
    os.makedirs(DEV, exist_ok=True)
    os.makedirs("tmp/h2c/configs", exist_ok=True)
    name = f"{b.PREFIX[tier]}-R100"
    control = b.CONTROL[tier]
    s0 = json.load(open(control))["search"]["iterationScale"]
    cu = b.write(f"{DEV}/backend-{name}-cuda.json", b.config(tier, "R100", "cuda", None, None))
    cp = b.write(f"{DEV}/backend-{name}-cpu.json", b.config(tier, "R100", "cpu", None, None))
    ctl, a_cu, a_cp = b.run_cost([control, cu, cp], 1, f"{DEV}/backend-{name}.csv")
    device = "cuda" if a_cu["msMean"] <= a_cp["msMean"] else "cpu"
    json.dump({"arm": name, "controlMs": ctl["msMean"], "cudaMs": a_cu["msMean"], "cpuMs": a_cp["msMean"], "device": device},
              open(f"{DEV}/backend-{name}.json", "w"), indent=1)
    points: list[tuple[float, float]] = []
    rounds, ok, scale = [], False, s0
    for k in range(MAX_ROUNDS):
        path = b.write(f"{DEV}/cal-{name}-r{k}.json", b.config(tier, "R100", device, None, scale))
        c, a = b.run_cost([control, path], 1, f"{DEV}/cal-{name}-r{k}.csv")
        ratio = a["msMean"] / c["msMean"]
        rounds.append({"round": k, "iterationScale": scale, "controlMs": c["msMean"], "armMs": a["msMean"], "ratio": ratio,
                       "armNetEvalsPerSearched": a["netEvalsPerSearched"], "armIterations": a["iterationsMean"],
                       "controlIterations": c["iterationsMean"]})
        print(json.dumps({"arm": name} | rounds[-1]), flush=True)
        if b.BAND[0] <= ratio <= b.BAND[1]:
            ok = True
            break
        if scale <= b.MIN_SCALE and ratio > b.BAND[1]:
            break
        points.append((scale, ratio))
        if len(points) == 1:
            nxt = scale / ratio
        else:
            (s1, r1), (s2, r2) = points[-2], points[-1]
            nxt = s2 + (1.0 - r2) * (s2 - s1) / (r2 - r1) if r2 != r1 else s2 / r2
            below = [s for s, r in points if r < 1.0]
            above = [s for s, r in points if r > 1.0]
            if below and above:
                lo, hi = max(below), min(above)
                if not (min(lo, hi) < nxt < max(lo, hi)):
                    nxt = (lo + hi) / 2.0
        scale = max(b.MIN_SCALE, nxt)
    json.dump({"arm": name, "control": control, "device": device, "rule": "secant/bisection, at most 10 rounds", "rounds": rounds,
               "feasible": ok, "converged": ok},
              open(f"{DEV}/calibration-{name}.json", "w"), indent=1)
    status = {"device": device, "run": ok}
    if ok:
        b.write(f"tmp/h2c/configs/{name}.json", b.config(tier, "R100", device, None, scale))
        status |= {"iterationScale": scale, "ratio": rounds[-1]["ratio"]}
    else:
        last = rounds[-1]
        why = "infeasible: over the control's time at one iteration" if scale <= b.MIN_SCALE else "did not converge in 10 rounds"
        status["reason"] = f"{why} (last ratio {last['ratio']:.3f} at scale {last['iterationScale']:.4f})"
    json.dump({"tier": tier, "runnable": [name] if ok else [], "arms": {name: status}}, open(f"tmp/h2c/arms-{tier}.json", "w"), indent=1)
    print(json.dumps({"tier": tier, name: status}))


if __name__ == "__main__":
    main(sys.argv[1])
