"""Hybrid H2b read-outs (research_paper/v5_hybrid_preregistered.md, "H2b"): the network at nano, lite and base,
with H2's rules (a copy of h2_report.py with the H2b tiers and paths).

    python3 engine-rs/scripts/h2b_report.py screen <tier>    # tmp/h2b/<tier>-screen.json (cleared arms, selected arm)
    python3 engine-rs/scripts/h2b_report.py confirm <tier>   # tmp/h2b/<tier>-confirm.json (pass / fail)
    python3 engine-rs/scripts/h2b_report.py report           # tmp/h2b/SUMMARY.txt and the results section

Inputs are `blokee-pentobi --mode one-blokee` logs under tmp/h2b/games/: <stage>-<tier>-<config>.jsonl (+ .timing.jsonl).
- Advantage of a game: the lone Blokee seat's score minus the mean of the three Pentobi seats.
- First place of a game: 1/k when the lone seat is among the k seats with the top score, else 0.
- Paired difference arm − control: per seed, the mean over its four seat rotations of (arm − control) on the same
  seed and seat; mean over seeds; 95% percentile bootstrap over seeds (2,000 resamples, seed 0).
- ms/move: the lone seat's own moves from its fifth on (index ≥ 4), as docs/BENCHMARK.md.
"""

from __future__ import annotations

import json
import os
import re
import sys

import numpy as np

G = "tmp/h2b/games"
H = "tmp/h2b"
TIERS = ["nano", "lite", "base"]
LEVEL = {"nano": 1, "lite": 3, "base": 5}
CONTROL_NAME = {"nano": "v5.3-nano", "lite": "v5.3-lite", "base": "v5.3"}
BEGIN, END = "<!-- H2B:AUTO:BEGIN -->", "<!-- H2B:AUTO:END -->"


def runnable(tier: str) -> list[str]:
    return json.load(open(f"{H}/arms-{tier}.json"))["runnable"]


def games(path: str) -> dict:
    out = {}
    for line in open(path):
        if not line.strip():
            continue
        d = json.loads(line)
        s = d["scores"]
        me = s[d["seat"]]
        others = [v for k, v in s.items() if k != d["seat"]]
        top = max(s.values())
        k = sum(1 for v in s.values() if v == top)
        out[(d["seed"], d["seat"])] = (me - sum(others) / 3.0, (1.0 / k) if me == top else 0.0)
    return out


def ms_per_move(path: str) -> float | None:
    if not os.path.exists(path):
        return None
    ms = [m for line in open(path) if line.strip() for m in json.loads(line)["blokeeMs"][4:]]
    return float(np.mean(ms)) if ms else None


def per_seed(g: dict, keys: list) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    seeds = sorted({s for s, _ in keys})
    idx = {s: i for i, s in enumerate(seeds)}
    adv = np.zeros(len(seeds))
    first = np.zeros(len(seeds))
    n = np.zeros(len(seeds))
    for k in keys:
        i = idx[k[0]]
        adv[i] += g[k][0]
        first[i] += g[k][1]
        n[i] += 1
    return adv / n, first / n, np.array(seeds)


def boot(x: np.ndarray, resamples: int = 2000) -> tuple[float, float]:
    rng = np.random.default_rng(0)
    m = [x[rng.integers(0, len(x), len(x))].mean() for _ in range(resamples)]
    lo, hi = np.percentile(m, [2.5, 97.5])
    return float(lo), float(hi)


def compare(stage: str, tier: str, arm: str) -> dict:
    c = games(f"{G}/{stage}-{tier}-control.jsonl")
    a = games(f"{G}/{stage}-{tier}-{arm}.jsonl")
    keys = sorted(set(c) & set(a))
    ca, cf, _ = per_seed(c, keys)
    aa, af, seeds = per_seed(a, keys)
    d, df = aa - ca, af - cf
    return {
        "arm": arm, "games": len(keys), "seeds": len(seeds), "missingGames": len(set(c) ^ set(a)),
        "control": {"advantage": float(ca.mean()), "advantageCI": boot(ca), "first": float(cf.mean()),
                    "msPerMove": ms_per_move(f"{G}/{stage}-{tier}-control.timing.jsonl")},
        "arm_": {"advantage": float(aa.mean()), "advantageCI": boot(aa), "first": float(af.mean()),
                 "msPerMove": ms_per_move(f"{G}/{stage}-{tier}-{arm}.timing.jsonl")},
        "diff": float(d.mean()), "diffCI": boot(d), "firstDiff": float(df.mean()), "firstDiffCI": boot(df),
    }


def screen(tier: str) -> None:
    rows = [compare("screen", tier, arm) for arm in runnable(tier)]
    cleared = [r for r in rows if r["diffCI"][0] > 0]
    selected = max(cleared, key=lambda r: r["diff"])["arm"] if cleared else None
    out = {"tier": tier, "rows": rows, "cleared": [r["arm"] for r in cleared], "selected": selected}
    json.dump(out, open(f"{H}/{tier}-screen.json", "w"), indent=1)
    print(json.dumps({"tier": tier, "cleared": out["cleared"], "selected": selected,
                      "diffs": {r["arm"]: (round(r["diff"], 2), [round(x, 2) for x in r["diffCI"]]) for r in rows}}))


def confirm(tier: str) -> None:
    arm = json.load(open(f"{H}/{tier}-screen.json"))["selected"]
    r = compare("confirm", tier, arm)
    r["pass"] = r["diffCI"][0] > 0 and r["firstDiffCI"][1] >= 0
    json.dump(r, open(f"{H}/{tier}-confirm.json", "w"), indent=1)
    print(json.dumps({"tier": tier, "arm": arm, "pass": r["pass"], "diff": r["diff"], "diffCI": r["diffCI"], "firstDiffCI": r["firstDiffCI"]}))


def load(path: str):
    try:
        return json.load(open(path))
    except (OSError, ValueError):
        return None


def fmt_ci(ci) -> str:
    return f"[{ci[0]:+.2f}, {ci[1]:+.2f}]"


def report() -> None:
    md: list[str] = []
    say = lambda s="": md.append(s)  # noqa: E731
    say("### H2b read-out (generated by `engine-rs/scripts/h2b_report.py`)")
    say()
    say("**Development steps** (recorded positions only, no games; one thread; equal time = 0.97–1.03 of the control's ms):")
    say()
    say("| Tier | Arm | Interior budget / T | Backend (CUDA ms / CPU ms at the control's scale) | iterationScale | Control ms | Arm ms | Ratio | Network evals / move | Runs? |")
    say("|---|---|---|---|---:|---:|---:|---:|---:|---|")
    for tier in TIERS:
        a = load(f"{H}/arms-{tier}.json")
        if not a:
            continue
        for name, st in a["arms"].items():
            b = load(f"{H}/dev/backend-{name}.json")
            c = load(f"{H}/dev/calibration-{name}.json")
            r = c["rounds"][-1] if c and c.get("rounds") else None
            be = f"{b['device']} ({b['cudaMs']:.2f} / {b['cpuMs']:.2f})" if b else "–"
            sc = f"{r['iterationScale']:.4f}" if r and r.get("iterationScale") is not None else "–"
            say(f"| {tier} | {name} | {a['budget']} / {a['T'] if name.endswith('RI') and a['T'] else '–'} | {be} | {sc} | "
                f"{r['controlMs']:.2f} | {r['armMs']:.2f} | {r['ratio']:.3f} | {r['armNetEvalsPerSearched']:.1f} | "
                f"{'yes' if st.get('run') else 'no: ' + st.get('reason', '')} |" if r else
                f"| {tier} | {name} | {a['budget']} / – | {be} | – | – | – | – | – | no: {st.get('reason', '')} |")
    say()
    for tier in TIERS:
        s = load(f"{H}/{tier}-screen.json")
        if not s:
            continue
        say(f"**{tier} screen** (lone seat vs three Pentobi level {LEVEL[tier]} seats, paired with `{CONTROL_NAME[tier]}` on the same seeds and seats):")
        say()
        say("| Arm | Games | Control adv. | Arm adv. | Paired Δ [95% CI] | First place control / arm | First Δ [95% CI] | ms/move control / arm | Cleared |")
        say("|---|---:|---|---|---|---|---|---|---|")
        for r in s["rows"]:
            c, a = r["control"], r["arm_"]
            ms = f"{c['msPerMove']:.1f} / {a['msPerMove']:.1f}" if c["msPerMove"] and a["msPerMove"] else "–"
            say(f"| {r['arm']} | {r['games']:,} | {c['advantage']:+.2f} {fmt_ci(c['advantageCI'])} | {a['advantage']:+.2f} {fmt_ci(a['advantageCI'])} | "
                f"**{r['diff']:+.2f} {fmt_ci(r['diffCI'])}** | {c['first']:.3f} / {a['first']:.3f} | {r['firstDiff']:+.3f} "
                f"[{r['firstDiffCI'][0]:+.3f}, {r['firstDiffCI'][1]:+.3f}] | {ms} | {'yes' if r['diffCI'][0] > 0 else 'no'} |")
        say()
        say(f"Selected for confirmation: {s['selected'] or 'none (null for this tier; no confirmation)'}.")
        say()
        cf = load(f"{H}/{tier}-confirm.json")
        if cf:
            c, a = cf["control"], cf["arm_"]
            say(f"**{tier} confirmation** ({cf['arm']}, {cf['games']:,} games on fresh seeds): paired Δ **{cf['diff']:+.2f} {fmt_ci(cf['diffCI'])}**, "
                f"first place Δ {cf['firstDiff']:+.3f} [{cf['firstDiffCI'][0]:+.3f}, {cf['firstDiffCI'][1]:+.3f}]; control {c['advantage']:+.2f}, "
                f"arm {a['advantage']:+.2f} against level {LEVEL[tier]}; ms/move {c['msPerMove'] or 0:.1f} / {a['msPerMove'] or 0:.1f}. "
                f"**{'Pass' if cf['pass'] else 'Fail'}** (rule: Δ lower bound > 0 and first-place Δ upper bound ≥ 0)."
                + (" A candidate for the tier's next version; Paul decides and names it." if cf["pass"] else ""))
            say()
    power = []
    for path in sorted(os.listdir(G)) if os.path.isdir(G) else []:
        if path.endswith(".gpu.csv"):
            vals = []
            for line in open(f"{G}/{path}"):
                m = re.match(r"\s*([\d.]+) W,\s*(\d+) %", line)
                if m:
                    vals.append((float(m.group(1)), float(m.group(2))))
            if vals:
                power.append(f"{path[:-8]}: {np.mean([v[0] for v in vals]):.0f} W, {np.mean([v[1] for v in vals]):.0f}% utilisation")
    if power:
        say("GPU power and utilisation during each run (`nvidia-smi`, every 5 s, whole GPU incl. the desktop): " + "; ".join(power) + ".")
        say()
    text = "\n".join(md)
    open(f"{H}/SUMMARY.txt", "w").write(re.sub(r"\*\*|`", "", text) + "\n")
    results = "research_paper/v5_hybrid_results.md"
    body = open(results).read()
    block = BEGIN + "\n" + text + "\n" + END
    if BEGIN in body and END in body:
        body = body[: body.index(BEGIN)] + block + body[body.index(END) + len(END):]
    else:
        body = body.rstrip("\n") + "\n\n## H2b: the network at nano, lite and base\n\n" + block + "\n"
    open(results, "w").write(body)
    print(re.sub(r"\*\*|`", "", text))


if __name__ == "__main__":
    {"screen": lambda: screen(sys.argv[2]), "confirm": lambda: confirm(sys.argv[2]), "report": report}[sys.argv[1]]()
