"""Sparring benchmark validation read-out (research_paper/v5_hybrid_preregistered.md, "Sparring benchmark validation").

    ml/.venv-hybrid/bin/python engine-rs/scripts/sparring_report.py     # tmp/spar/report.{json,md}

Per field (S-NO, S-T) and arm: the paired difference arm - control on the same seeds and seats (games of
tmp/spar/games/<field>-<config>.jsonl; hq_tools.compare's statistic), beside the arm's Pentobi screen difference. Criteria,
per field: Spearman rank correlation of Pentobi difference vs sparring difference across arms >= 0.7; the sign matches on
every arm whose Pentobi 95% interval excludes 0; arms sharing a control are ordered the same as by Pentobi. A field
passes only if all three hold. Throughput per field: games per hour per thread and peak memory per process.
"""

from __future__ import annotations

import json
import os
import sys

import numpy as np
from scipy.stats import spearmanr

sys.path.insert(0, os.path.dirname(__file__))
from hq_tools import boot, games  # noqa: E402

H = "tmp/spar"
# arm name -> (control name, Pentobi screen file, arm name in that file)
ARMS = {
    "H2-T-R50": ("C-turbo", "tmp/h2/turbo-screen.json", "T-R50"), "H2-T-R100": ("C-turbo", "tmp/h2/turbo-screen.json", "T-R100"),
    "H2-T-RI": ("C-turbo", "tmp/h2/turbo-screen.json", "T-RI"), "H2-P-R50": ("C-pro", "tmp/h2/pro-screen.json", "P-R50"),
    "H2-P-RI": ("C-pro", "tmp/h2/pro-screen.json", "P-RI"), "H2b-N-NO": ("C-nano", "tmp/h2b/nano-screen.json", "N-NO"),
    "H2c-N-R100": ("C-nano", "tmp/h2c/nano-screen.json", "N-R100"), "H2b-L-R100": ("C-lite", "tmp/h2b/lite-screen.json", "L-R100"),
    "H2b-L-NO": ("C-lite", "tmp/h2b/lite-screen.json", "L-NO"), "H2c-L-R100": ("C-lite", "tmp/h2c/lite-screen.json", "L-R100"),
    "H2b-B-R100": ("C-base", "tmp/h2b/base-screen.json", "B-R100"), "H2b-B-RI": ("C-base", "tmp/h2b/base-screen.json", "B-RI"),
    "PB-P-R100I": ("C-pblend", "tmp/pblend/pro-screen.json", "P-R100I"),
}


def paired(field: str, arm: str, control: str):
    a, c = f"{H}/games/{field}-{arm}.jsonl", f"{H}/games/{field}-{control}.jsonl"
    if not (os.path.exists(a) and os.path.exists(c)):
        return None
    ga, gc = games(a), games(c)
    keys = sorted(set(ga) & set(gc))
    seeds = sorted({k[0] for k in keys})
    idx = {s: i for i, s in enumerate(seeds)}
    d, n = np.zeros(len(seeds)), np.zeros(len(seeds))
    for k in keys:
        d[idx[k[0]]] += ga[k][0] - gc[k][0]
        n[idx[k[0]]] += 1
    d /= n
    return {"diff": float(d.mean()), "diffCI": boot(d), "games": len(keys)}


def main() -> None:
    rows = []
    for arm, (control, screen, name) in ARMS.items():
        try:
            r = next(x for x in json.load(open(screen))["rows"] if x["arm"] == name)
        except (OSError, StopIteration):
            continue
        row = {"arm": arm, "control": control, "pentobi": r["diff"], "pentobiCI": r["diffCI"]}
        for field in ("S-NO", "S-T"):
            row[field] = paired(field, arm, control)
        rows.append(row)
    out = {"rows": rows, "fields": {}}
    for field in ("S-NO", "S-T"):
        rr = [r for r in rows if r[field]]
        if len(rr) < 3:
            continue
        p = np.array([r["pentobi"] for r in rr])
        s = np.array([r[field]["diff"] for r in rr])
        rho = float(spearmanr(p, s).statistic)
        signs = all(np.sign(r[field]["diff"]) == np.sign(r["pentobi"]) for r in rr if r["pentobiCI"][0] > 0 or r["pentobiCI"][1] < 0)
        order = True
        for ctl in {r["control"] for r in rr}:
            grp = [r for r in rr if r["control"] == ctl]
            if len(grp) > 1:
                order &= [r["arm"] for r in sorted(grp, key=lambda r: r["pentobi"])] == [r["arm"] for r in sorted(grp, key=lambda r: r[field]["diff"])]
        # Descriptive (not a criterion): the sparring intervals' half-width against the Pentobi gaps between arms that
        # share a control, i.e. whether the order rule could be met at this number of seeds.
        half = [(r[field]["diffCI"][1] - r[field]["diffCI"][0]) / 2 for r in rr]
        gaps = []
        for ctl in {r["control"] for r in rr}:
            ps = sorted(r["pentobi"] for r in rr if r["control"] == ctl)
            gaps += [b - a for a, b in zip(ps, ps[1:])]
        metas = [json.load(open(f"{H}/games/{f}")) for f in os.listdir(f"{H}/games") if f.startswith(field) and f.endswith(".meta.json")]
        gph = sum(m["games"] for m in metas) / max(1, sum(m["seconds"] * m["threads"] for m in metas)) * 3600
        out["fields"][field] = {"arms": len(rr), "spearman": rho, "signMatch": signs, "orderMatch": order,
                                "pass": rho >= 0.7 and signs and order, "gamesPerHourPerThread": gph,
                                "ciHalfWidthMean": float(np.mean(half)), "ciHalfWidthRange": [float(min(half)), float(max(half))],
                                "pentobiGapsWithinControl": [float(g) for g in sorted(gaps)],
                                "maxRssMBPerProcess": max(m["maxRssKB"] for m in metas) / 1024 if metas else None,
                                "gamesPerHourPerThreadByTier": {t: sum(m["games"] for m in metas if m["tier"] == t) / max(1, sum(m["seconds"] * m["threads"] for m in metas if m["tier"] == t)) * 3600
                                                                for t in sorted({m["tier"] for m in metas})}}
    json.dump(out, open(f"{H}/report.json", "w"), indent=1)
    md = ["| Arm | Control | Pentobi Δ [95% CI] | S-NO Δ [95% CI] | S-T Δ [95% CI] |", "|---|---|---|---|---|"]
    f = lambda x: f"{x['diff']:+.2f} [{x['diffCI'][0]:+.2f}, {x['diffCI'][1]:+.2f}]" if x else "–"  # noqa: E731
    for r in rows:
        md.append(f"| {r['arm']} | {r['control']} | {r['pentobi']:+.2f} [{r['pentobiCI'][0]:+.2f}, {r['pentobiCI'][1]:+.2f}] | {f(r['S-NO'])} | {f(r['S-T'])} |")
    md += ["", "| Field | Arms | Spearman | Signs match | Order within control | Pass | Games/h per thread | Peak RSS per process (MB) |", "|---|---:|---:|---|---|---|---:|---:|"]
    for k, v in out["fields"].items():
        md.append(f"| {k} | {v['arms']} | {v['spearman']:.2f} | {v['signMatch']} | {v['orderMatch']} | {'**pass**' if v['pass'] else '**fail**'} | "
                  f"{v['gamesPerHourPerThread']:.0f} | {v['maxRssMBPerProcess']:.0f} |")
    md.append("")
    for k, v in out["fields"].items():
        g = v["pentobiGapsWithinControl"]
        md.append(f"Descriptive, {k}: sparring 95% CI half-width per arm {v['ciHalfWidthMean']:.2f} on average "
                  f"({v['ciHalfWidthRange'][0]:.2f}-{v['ciHalfWidthRange'][1]:.2f}); Pentobi differences between neighbouring arms "
                  f"within a control: {', '.join(f'{x:.2f}' for x in g) if g else 'none'}" + (f" (median {np.median(g):.2f})." if g else "."))
    open(f"{H}/report.md", "w").write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
