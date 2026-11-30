"""Shared tools for the hybrid queue's stages (pblend, h3a, h4, ultra): equal-wall-time calibration on recorded
positions and the screen / confirmation rules of H2 (research_paper/v5_hybrid_preregistered.md).

    python3 engine-rs/scripts/hq_tools.py calibrate <stage-dir> <arm> <control.json> <arm-template.json> [positions]
    python3 engine-rs/scripts/hq_tools.py screen  <stage-dir> <tier> <arm>...     # <stage-dir>/<tier>-screen.json
    python3 engine-rs/scripts/hq_tools.py confirm <stage-dir> <tier>              # <stage-dir>/<tier>-confirm.json
    python3 engine-rs/scripts/hq_tools.py report  <stage-dir> <title> <results-marker> <tier:level:control-name>...

Calibration: the arm's `iterationScale` (starting from the template's) is multiplied by control ms / arm ms until the
ratio of mean ms per position is within 0.97-1.03, at most 6 rounds, one thread, the positions `p4_cost` takes from
tmp/h0/x1-l6a.moves.jsonl (own moves 3+; default 150), `examples/h2_cost.rs` (untimed warm-up per config). Exit 2 if
it does not converge. Screens and confirmations: as h2_report.py (paired by seed and seat, bootstrap over seeds,
2,000 resamples, seed 0; clear: lower bound > 0; confirm: lower bound > 0 and first-place upper bound >= 0).
"""

from __future__ import annotations

import csv
import json
import os
import re
import subprocess
import sys

import numpy as np

POSITIONS = "tmp/h0/x1-l6a.moves.jsonl"
BAND = (0.97, 1.03)


def run_cost(cost: str, configs: list[str], threads: int, out: str, n: int) -> list[dict]:
    subprocess.run([cost, POSITIONS, str(n), str(threads), out, *configs], check=True)
    rows = list(csv.DictReader(open(out)))
    per = []
    for k in range(len(configs)):
        r = [x for x in rows if int(x["config"]) == k]
        s = [x for x in r if int(x["iterations"]) > 0]
        per.append({"msMean": sum(float(x["ms"]) for x in r) / len(r),
                    "iterationsMean": sum(int(x["iterations"]) for x in s) / max(1, len(s)),
                    "netEvalsPerSearched": sum(int(x["net_evals"]) for x in s) / max(1, len(s))})
    return per


def calibrate(stage: str, arm: str, control: str, template: str, n: int = 150) -> None:
    cost = f"{stage}/bin/h2_cost"
    os.makedirs(f"{stage}/dev", exist_ok=True)
    os.makedirs(f"{stage}/configs", exist_ok=True)
    c = json.load(open(template))
    scale = c["search"]["iterationScale"]
    rounds = []
    for k in range(6):
        c["search"]["iterationScale"] = scale
        path = f"{stage}/dev/cal-{arm}-r{k}.json"
        json.dump(c, open(path, "w"), indent=1)
        ctl, a = run_cost(cost, [control, path], 1, f"{stage}/dev/cal-{arm}-r{k}.csv", n)
        ratio = a["msMean"] / ctl["msMean"]
        rounds.append({"round": k, "iterationScale": scale, "controlMs": ctl["msMean"], "armMs": a["msMean"], "ratio": ratio,
                       "armNetEvalsPerSearched": a["netEvalsPerSearched"], "armIterations": a["iterationsMean"],
                       "controlIterations": ctl["iterationsMean"]})
        print(json.dumps({"arm": arm} | rounds[-1]), flush=True)
        if BAND[0] <= ratio <= BAND[1]:
            json.dump(c, open(f"{stage}/configs/{arm}.json", "w"), indent=1)
            json.dump({"arm": arm, "control": control, "rounds": rounds, "converged": True}, open(f"{stage}/dev/calibration-{arm}.json", "w"), indent=1)
            return
        scale = scale / ratio
    json.dump({"arm": arm, "control": control, "rounds": rounds, "converged": False}, open(f"{stage}/dev/calibration-{arm}.json", "w"), indent=1)
    sys.exit(2)


def games(path: str) -> dict:
    out = {}
    for line in open(path):
        if line.strip():
            d = json.loads(line)
            s = d["scores"]
            me = s[d["seat"]]
            top = max(s.values())
            k = sum(1 for v in s.values() if v == top)
            out[(d["seed"], d["seat"])] = (me - (sum(s.values()) - me) / 3.0, (1.0 / k) if me == top else 0.0)
    return out


def ms_per_move(path: str):
    if not os.path.exists(path):
        return None
    ms = [m for line in open(path) if line.strip() for m in json.loads(line)["blokeeMs"][4:]]
    return float(np.mean(ms)) if ms else None


def boot(x: np.ndarray) -> list[float]:
    rng = np.random.default_rng(0)
    m = [x[rng.integers(0, len(x), len(x))].mean() for _ in range(2000)]
    return [float(v) for v in np.percentile(m, [2.5, 97.5])]


def compare(stage: str, phase: str, tier: str, arm: str) -> dict:
    G = f"{stage}/games"
    c, a = games(f"{G}/{phase}-{tier}-control.jsonl"), games(f"{G}/{phase}-{tier}-{arm}.jsonl")
    keys = sorted(set(c) & set(a))
    seeds = sorted({k[0] for k in keys})
    idx = {s: i for i, s in enumerate(seeds)}
    arr = np.zeros((4, len(seeds)))
    n = np.zeros(len(seeds))
    for k in keys:
        i = idx[k[0]]
        arr[:, i] += [c[k][0], c[k][1], a[k][0], a[k][1]]
        n[i] += 1
    arr /= n
    d, df = arr[2] - arr[0], arr[3] - arr[1]
    return {"arm": arm, "games": len(keys), "seeds": len(seeds),
            "control": {"advantage": float(arr[0].mean()), "advantageCI": boot(arr[0]), "first": float(arr[1].mean()),
                        "msPerMove": ms_per_move(f"{G}/{phase}-{tier}-control.timing.jsonl")},
            "arm_": {"advantage": float(arr[2].mean()), "advantageCI": boot(arr[2]), "first": float(arr[3].mean()),
                     "msPerMove": ms_per_move(f"{G}/{phase}-{tier}-{arm}.timing.jsonl")},
            "diff": float(d.mean()), "diffCI": boot(d), "firstDiff": float(df.mean()), "firstDiffCI": boot(df)}


def screen(stage: str, tier: str, arms: list[str]) -> None:
    rows = [compare(stage, "screen", tier, a) for a in arms]
    cleared = [r for r in rows if r["diffCI"][0] > 0]
    sel = max(cleared, key=lambda r: r["diff"])["arm"] if cleared else None
    json.dump({"tier": tier, "rows": rows, "cleared": [r["arm"] for r in cleared], "selected": sel}, open(f"{stage}/{tier}-screen.json", "w"), indent=1)
    print(json.dumps({"tier": tier, "selected": sel, "diffs": {r["arm"]: [round(r["diff"], 2)] + [round(x, 2) for x in r["diffCI"]] for r in rows}}))


def confirm(stage: str, tier: str) -> None:
    arm = json.load(open(f"{stage}/{tier}-screen.json"))["selected"]
    r = compare(stage, "confirm", tier, arm)
    r["pass"] = r["diffCI"][0] > 0 and r["firstDiffCI"][1] >= 0
    json.dump(r, open(f"{stage}/{tier}-confirm.json", "w"), indent=1)
    print(json.dumps({"tier": tier, "arm": arm, "pass": r["pass"], "diff": r["diff"], "diffCI": r["diffCI"]}))


def load(path: str):
    try:
        return json.load(open(path))
    except (OSError, ValueError):
        return None


def ci(v) -> str:
    return f"[{v[0]:+.2f}, {v[1]:+.2f}]"


def report(stage: str, title: str, marker: str, tiers: list[str]) -> None:
    md = [f"### {title} (generated by `engine-rs/scripts/hq_tools.py`)", ""]
    cals = sorted(p for p in os.listdir(f"{stage}/dev") if p.startswith("calibration-")) if os.path.isdir(f"{stage}/dev") else []
    if cals:
        md += ["**Equal wall time** (one thread, recorded positions; 0.97–1.03 of the control's ms):", "",
               "| Arm | Control | iterationScale | Control ms | Arm ms | Ratio | Network evals / searched move | Converged |", "|---|---|---:|---:|---:|---:|---:|---|"]
        for p in cals:
            c = load(f"{stage}/dev/{p}")
            r = c["rounds"][-1]
            md.append(f"| {c['arm']} | `{c['control']}` | {r['iterationScale']:.3f} | {r['controlMs']:.1f} | {r['armMs']:.1f} | {r['ratio']:.3f} | "
                      f"{r['armNetEvalsPerSearched']:.1f} | {'yes' if c['converged'] else 'no'} |")
        md.append("")
    for spec in tiers:
        tier, level, control = spec.split(":")
        s = load(f"{stage}/{tier}-screen.json")
        if not s:
            continue
        md += [f"**{tier} screen** (lone seat vs three Pentobi level {level} seats, paired with `{control}` on the same seeds and seats):", "",
               "| Arm | Games | Control adv. | Arm adv. | Paired Δ [95% CI] | First place control / arm | First Δ [95% CI] | ms/move control / arm | Cleared |",
               "|---|---:|---|---|---|---|---|---|---|"]
        for r in s["rows"]:
            c, a = r["control"], r["arm_"]
            ms = f"{c['msPerMove']:.1f} / {a['msPerMove']:.1f}" if c["msPerMove"] and a["msPerMove"] else "–"
            md.append(f"| {r['arm']} | {r['games']:,} | {c['advantage']:+.2f} {ci(c['advantageCI'])} | {a['advantage']:+.2f} {ci(a['advantageCI'])} | "
                      f"**{r['diff']:+.2f} {ci(r['diffCI'])}** | {c['first']:.3f} / {a['first']:.3f} | {r['firstDiff']:+.3f} "
                      f"[{r['firstDiffCI'][0]:+.3f}, {r['firstDiffCI'][1]:+.3f}] | {ms} | {'yes' if r['diffCI'][0] > 0 else 'no'} |")
        md += ["", f"Selected for confirmation: {s['selected'] or 'none (null for this tier; no confirmation)'}.", ""]
        cf = load(f"{stage}/{tier}-confirm.json")
        if cf:
            md += [f"**{tier} confirmation** ({cf['arm']}, {cf['games']:,} games on fresh seeds): paired Δ **{cf['diff']:+.2f} {ci(cf['diffCI'])}**, "
                   f"first place Δ {cf['firstDiff']:+.3f} [{cf['firstDiffCI'][0]:+.3f}, {cf['firstDiffCI'][1]:+.3f}]. **{'Pass' if cf['pass'] else 'Fail'}** "
                   "(rule: Δ lower bound > 0 and first-place Δ upper bound ≥ 0)." + (" A candidate; Paul decides and names it." if cf["pass"] else ""), ""]
    benches = sorted(p for p in os.listdir(stage) if p.startswith("bench-") and p.endswith(".json")) if os.path.isdir(stage) else []
    if benches:
        md += ["**Benchmark** (docs/BENCHMARK.md: lone seat vs three seats of each anchor level; the score is the level where the "
               "advantage crosses zero, interpolated linearly; interval: 2,000 bootstrap replicates resampling seeds within each anchor):", "",
               "| Engine | Lower anchor | Upper anchor | Score [95% CI] | ms/move (lower / upper) |", "|---|---|---|---|---|"]
        md += [bench_md(f"{stage}/{p}") for p in benches] + [""]
    extra = f"{stage}/extra.md"
    if os.path.exists(extra):
        md += [open(extra).read(), ""]
    text = "\n".join(md)
    open(f"{stage}/SUMMARY.txt", "w").write(re.sub(r"\*\*|`", "", text) + "\n")
    results = "research_paper/v5_hybrid_results.md"
    body = open(results).read()
    begin, end = f"<!-- {marker}:AUTO:BEGIN -->", f"<!-- {marker}:AUTO:END -->"
    block = begin + "\n" + text + "\n" + end
    if begin in body and end in body:
        body = body[: body.index(begin)] + block + body[body.index(end) + len(end):]
    else:
        body = body.rstrip("\n") + f"\n\n## {title}\n\n" + block + "\n"
    open(results, "w").write(body)
    print(re.sub(r"\*\*|`", "", text))


def bench(stage: str, label: str, lo: int, hi: int) -> None:
    """docs/BENCHMARK.md's score from a lone seat's games against two anchors lo < hi (files
    <stage>/games/bench-<label>-L<k>.jsonl): mean advantage per anchor (over seeds), the break-even level
    lo + a_lo / (a_lo - a_hi) when a_lo > 0 > a_hi (else not bracketed), and a 95% interval from 2,000 bootstrap
    replicates resampling seeds within each anchor."""
    per = {}
    for k in (lo, hi):
        g = games(f"{stage}/games/bench-{label}-L{k}.jsonl")
        seeds = sorted({s for s, _ in g})
        adv = np.array([np.mean([v[0] for (s2, _), v in g.items() if s2 == s]) for s in seeds])
        first = np.mean([v[1] for v in g.values()])
        per[k] = {"seeds": len(seeds), "games": len(g), "advantage": float(adv.mean()), "advantageCI": boot(adv), "first": float(first),
                  "msPerMove": ms_per_move(f"{stage}/games/bench-{label}-L{k}.timing.jsonl"), "_adv": adv}

    def score(a_lo, a_hi):
        return lo + a_lo / (a_lo - a_hi) if a_lo > 0 > a_hi else None

    point = score(per[lo]["advantage"], per[hi]["advantage"])
    rng = np.random.default_rng(0)
    reps = []
    for _ in range(2000):
        a = per[lo]["_adv"][rng.integers(0, len(per[lo]["_adv"]), len(per[lo]["_adv"]))].mean()
        b = per[hi]["_adv"][rng.integers(0, len(per[hi]["_adv"]), len(per[hi]["_adv"]))].mean()
        v = score(a, b)
        reps.append(np.nan if v is None else v)
    reps = np.array(reps)
    ok = np.isfinite(reps)
    out = {"label": label, "anchors": [lo, hi], "score": point,
           "scoreCI": [float(x) for x in np.percentile(reps[ok], [2.5, 97.5])] if ok.mean() > 0.5 else None,
           "bracketedShare": float(ok.mean()),
           "note": None if point is not None else ("above the upper anchor" if per[hi]["advantage"] > 0 else "below the lower anchor"),
           "levels": {str(k): {x: y for x, y in v.items() if x != "_adv"} for k, v in per.items()}}
    json.dump(out, open(f"{stage}/bench-{label}.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "levels"}))


def bench_md(path: str) -> str:
    b = load(path)
    if not b:
        return ""
    lo, hi = b["anchors"]
    L = b["levels"]
    sc = (f"**{b['score']:.2f}**" + (f" [{b['scoreCI'][0]:.2f}, {b['scoreCI'][1]:.2f}]" if b["scoreCI"] else "")) if b["score"] is not None else f"not bracketed ({b['note']})"
    return (f"| `{b['label']}` | L{lo} {L[str(lo)]['advantage']:+.2f} {ci(L[str(lo)]['advantageCI'])} ({L[str(lo)]['seeds']} seeds) | "
            f"L{hi} {L[str(hi)]['advantage']:+.2f} {ci(L[str(hi)]['advantageCI'])} ({L[str(hi)]['seeds']} seeds) | {sc} | "
            f"{(L[str(lo)]['msPerMove'] or 0):.0f} / {(L[str(hi)]['msPerMove'] or 0):.0f} |")


if __name__ == "__main__":
    cmd, stage = sys.argv[1], sys.argv[2]
    if cmd == "calibrate":
        calibrate(stage, sys.argv[3], sys.argv[4], sys.argv[5], int(sys.argv[6]) if len(sys.argv) > 6 else 150)
    elif cmd == "screen":
        screen(stage, sys.argv[3], sys.argv[4:])
    elif cmd == "confirm":
        confirm(stage, sys.argv[3])
    elif cmd == "report":
        report(stage, sys.argv[3], sys.argv[4], sys.argv[5:])
    elif cmd == "bench":
        bench(stage, sys.argv[3], int(sys.argv[4]), int(sys.argv[5]))
