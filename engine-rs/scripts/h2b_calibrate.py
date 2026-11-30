"""Hybrid H2b development steps (research_paper/v5_hybrid_preregistered.md, "H2b"): the network at nano, lite and
base. No game is played here; every measurement is a search on recorded positions (`examples/h2_cost.rs`: the
lone Blokee seat's decisions at own moves 3+ of tmp/h0/x1-l6a.moves.jsonl, 600 sampled evenly, budget 300, fixed
RNG seeds, one untimed warm-up per config).

    python3 engine-rs/scripts/h2b_calibrate.py tier <tier>     # all development steps for one tier

Writes tmp/h2b/configs/<arm>.json for every arm that can run at equal wall time, tmp/h2b/dev/*.json with every
measurement, and tmp/h2b/arms-<tier>.json (runnable arms; arms not run and why).
Run from the repo root with `source engine-rs/scripts/h0-env.sh` done.
"""

from __future__ import annotations

import copy
import csv
import json
import math
import os
import subprocess
import sys

MODEL = "engine-rs/models/v5.5e-net.fp32.onnx"
POSITIONS = "tmp/h0/x1-l6a.moves.jsonl"
N_POSITIONS = 600
COST = os.environ.get("H2_COST", "tmp/h2b/bin/h2_cost")
DEV = "tmp/h2b/dev"
CONTROL = {"nano": "engine-rs/configs/v5.3-nano.json", "lite": "engine-rs/configs/v5.3-lite.json", "base": "engine-rs/configs/v5.3.json"}
PREFIX = {"nano": "N", "lite": "L", "base": "B"}
CALL_MS = 1.27  # H1's measured median batch-1 call on CUDA (the interior-call budget is set from it)
T_CANDIDATES = [16, 32, 64, 128, 256, 512, 1024, 2048, 4096, 8192, 16384]
BAND = (0.97, 1.03)
MAX_ROUNDS = 6
MIN_SCALE = 1.0 / 300.0  # budget 300 × scale = one iteration


def net_block(arm_kind: str, device: str, T: int | None) -> dict:
    ev = {"backend": "ort", "model": MODEL, "device": device, "format": "v3", "head": "teacher"}
    if device == "cpu":
        ev["threads"] = 1
    block = {"evaluator": ev, "temperature": 1.0, "rootBlend": 1.0}
    if arm_kind == "RI":
        block |= {"interiorVisits": T, "interiorBlend": 0.5}
    if arm_kind == "NO":
        block = {"evaluator": ev, "networkOnly": True, "rootBlend": 0.0}
    return block


def config(tier: str, arm_kind: str, device: str, T: int | None, scale: float | None) -> dict:
    c = copy.deepcopy(json.load(open(CONTROL[tier])))
    c["native"]["net"] = net_block(arm_kind, device, T)
    if scale is not None:
        c["search"]["iterationScale"] = scale
    return c


def write(path: str, c: dict) -> str:
    json.dump(c, open(path, "w"), indent=1)
    return path


def run_cost(configs: list[str], threads: int, out: str) -> list[dict]:
    subprocess.run([COST, POSITIONS, str(N_POSITIONS), str(threads), out, *configs], check=True)
    rows = list(csv.DictReader(open(out)))
    per = []
    for k in range(len(configs)):
        r = [x for x in rows if int(x["config"]) == k]
        searched = [x for x in r if int(x["iterations"]) > 0 or int(x["net_evals"]) > 0]
        per.append({
            "config": configs[k], "positions": len(r),
            "msMean": sum(float(x["ms"]) for x in r) / len(r),
            "iterationsMean": sum(int(x["iterations"]) for x in searched) / max(1, len(searched)),
            "netEvalsPerSearched": sum(int(x["net_evals"]) for x in searched) / max(1, len(searched)),
        })
    return per


def tier_steps(tier: str) -> None:
    os.makedirs(DEV, exist_ok=True)
    os.makedirs("tmp/h2b/configs", exist_ok=True)
    p = PREFIX[tier]
    scale0 = json.load(open(CONTROL[tier]))["search"]["iterationScale"]
    arms: list[tuple[str, str]] = [(f"{p}-R100", "R100"), (f"{p}-RI", "RI")] + ([(f"{p}-NO", "NO")] if tier in ("nano", "lite") else [])
    status: dict[str, dict] = {}

    # 1. Interior-call budget: B = floor(0.1 × control ms / 1.27 ms); T = the smallest candidate with at most
    #    1 + B network evaluations per searched move; RI is not run when B = 0 or no T qualifies.
    control = run_cost([CONTROL[tier]], 1, f"{DEV}/{tier}-control.csv")[0]
    budget = math.floor(0.1 * control["msMean"] / CALL_MS)
    T = None
    if budget >= 1:
        cands = []
        for t in T_CANDIDATES:
            path = write(f"{DEV}/probe-{tier}-T{t}.json", config(tier, "RI", "cuda", t, None))
            cands.append({"T": t} | run_cost([path], 8, f"{DEV}/probe-{tier}-T{t}.csv")[0])
        T = next((c["T"] for c in cands if c["netEvalsPerSearched"] <= 1 + budget), None)
        json.dump({"tier": tier, "budget": budget, "controlMs": control["msMean"], "candidates": cands, "T": T},
                  open(f"{DEV}/probe-t-{tier}.json", "w"), indent=1)
    else:
        json.dump({"tier": tier, "budget": budget, "controlMs": control["msMean"], "T": None},
                  open(f"{DEV}/probe-t-{tier}.json", "w"), indent=1)
    if T is None:
        status[f"{p}-RI"] = {"run": False, "reason": f"interior calls not affordable (budget {budget} calls per move at "
                                                     f"{control['msMean']:.2f} ms control time)" if budget < 1 else "no T within the budget"}
        arms = [a for a in arms if a[1] != "RI"]

    # 2. Backend per arm: control, the arm on CUDA and on the CPU provider (one thread), at the control's scale,
    #    one thread, same positions; the lower arm ms wins.
    for name, kind in arms:
        cu = write(f"{DEV}/backend-{name}-cuda.json", config(tier, kind, "cuda", T, None))
        cp = write(f"{DEV}/backend-{name}-cpu.json", config(tier, kind, "cpu", T, None))
        ctl, a_cu, a_cp = run_cost([CONTROL[tier], cu, cp], 1, f"{DEV}/backend-{name}.csv")
        device = "cuda" if a_cu["msMean"] <= a_cp["msMean"] else "cpu"
        json.dump({"arm": name, "controlMs": ctl["msMean"], "cudaMs": a_cu["msMean"], "cpuMs": a_cp["msMean"], "device": device},
                  open(f"{DEV}/backend-{name}.json", "w"), indent=1)
        status[name] = {"device": device}

    # 3. Equal wall time (0.97-1.03 of the control's ms, one thread, network calls included). The network-only arm has
    #    no search to scale: it runs if its ratio is at most 1.03 (below 0.97 it simply uses less time), else infeasible.
    for name, kind in arms:
        device = status[name]["device"]
        if kind == "NO":
            path = write(f"{DEV}/cal-{name}.json", config(tier, kind, device, T, None))
            ctl, a = run_cost([CONTROL[tier], path], 1, f"{DEV}/cal-{name}.csv")
            ratio = a["msMean"] / ctl["msMean"]
            ok = ratio <= BAND[1]
            json.dump({"arm": name, "device": device, "rounds": [{"round": 0, "iterationScale": None, "controlMs": ctl["msMean"],
                       "armMs": a["msMean"], "ratio": ratio, "armNetEvalsPerSearched": a["netEvalsPerSearched"]}], "feasible": ok},
                      open(f"{DEV}/calibration-{name}.json", "w"), indent=1)
            if ok:
                write(f"tmp/h2b/configs/{name}.json", config(tier, kind, device, T, None))
            status[name] |= {"run": ok, "ratio": ratio} | ({} if ok else {"reason": f"infeasible: {ratio:.2f}× the control's time with no search"})
            continue
        scale, rounds, ok = scale0, [], False
        for k in range(MAX_ROUNDS):
            path = write(f"{DEV}/cal-{name}-r{k}.json", config(tier, kind, device, T, scale))
            ctl, a = run_cost([CONTROL[tier], path], 1, f"{DEV}/cal-{name}-r{k}.csv")
            ratio = a["msMean"] / ctl["msMean"]
            rounds.append({"round": k, "iterationScale": scale, "controlMs": ctl["msMean"], "armMs": a["msMean"], "ratio": ratio,
                           "armNetEvalsPerSearched": a["netEvalsPerSearched"], "armIterations": a["iterationsMean"],
                           "controlIterations": ctl["iterationsMean"]})
            print(json.dumps({"arm": name} | rounds[-1]), flush=True)
            if BAND[0] <= ratio <= BAND[1]:
                ok = True
                break
            if scale <= MIN_SCALE and ratio > BAND[1]:
                break  # even one iteration is over the control's time
            scale = max(MIN_SCALE, scale / ratio)
        json.dump({"arm": name, "device": device, "T": T if kind == "RI" else None, "rounds": rounds, "feasible": ok},
                  open(f"{DEV}/calibration-{name}.json", "w"), indent=1)
        if ok:
            write(f"tmp/h2b/configs/{name}.json", config(tier, kind, device, T, scale))
            status[name] |= {"run": True, "iterationScale": scale, "ratio": rounds[-1]["ratio"]}
        else:
            last = rounds[-1]
            why = "infeasible: over the control's time at one iteration" if scale <= MIN_SCALE else "did not converge in 6 rounds"
            status[name] |= {"run": False, "reason": f"{why} (last ratio {last['ratio']:.3f} at scale {last['iterationScale']:.4f})"}
    runnable = [name for name, s in status.items() if s.get("run")]
    json.dump({"tier": tier, "T": T, "budget": budget, "runnable": runnable, "arms": status},
              open(f"tmp/h2b/arms-{tier}.json", "w"), indent=1)
    print(json.dumps({"tier": tier, "runnable": runnable, "arms": status}))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "tier":
        tier_steps(sys.argv[2])
    else:
        sys.exit(__doc__)
