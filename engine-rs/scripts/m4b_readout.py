#!/usr/bin/env python3
"""M4B read-out (research_paper/v5_move4_block_preregistered.md).

  m4b_readout.py rates   <probe.jsonl>
      switch rates of the three preregistered variants on probed games (and the probe's reproduction check)
  m4b_readout.py only    <probe.jsonl> <r> <g> <out.txt>
      the "<seed> <colour>" list of games where variant (r, g) switches
  m4b_readout.py screen  <probe.jsonl> <r> <g> <control.moves.jsonl> <arm.moves.jsonl> [--complete-seeds]
      paired screen: arm minus control over every probed game, non-switching games 0
"""
import json
import random
import statistics
import sys
from collections import defaultdict

VARIANTS = [(0.5, 2.0), (0.3, 1.0), (0.7, 3.0)]
COLOURS = ["blue", "green", "purple", "yellow"]


def read(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def switch(p, r, g):
    """The rule (engine::next_seat_block_pick) on the probe's examined list: the switched-to move or None."""
    ex = p.get("examined") or []
    if p.get("status") != "ok" or not p.get("searched") or len(ex) < 2:
        return None
    lead = ex[0]
    best = None
    for i, e in enumerate(ex[1:4], start=1):
        ok = e["visits"] >= r * lead["visits"] and e["size"] == lead["size"] and e["ownAfter"] >= lead["ownAfter"]
        if ok and (best is None or e["blockPp"] > best[1] or (e["blockPp"] == best[1] and e["visits"] > best[2])):
            best = (i, e["blockPp"], e["visits"])
    if best and best[1] - lead["blockPp"] >= g:
        return ex[best[0]]["mv"]
    return None


def reproduction(probes):
    ok = [p for p in probes if p["status"] == "ok"]
    return {"probed": len(probes), "ok": len(ok), "recorded_move_reproduced": sum(p["match"] for p in ok),
            "all_reproduced": all(p["match"] for p in ok), "rule_us_max": max(p["ruleUs"] for p in ok),
            "search_ms_median": statistics.median(p["searchMs"] for p in ok)}


def rates(probes):
    out = {"reproduction": reproduction(probes)}
    n = len(probes)
    for r, g in VARIANTS:
        s = sum(switch(p, r, g) is not None for p in probes)
        out[f"r={r},g={g}"] = {"switched": s, "rate": s / n}
    prim = [switch(p, 0.5, 2.0) for p in probes]
    out["engine_agrees_with_python_at_primary"] = all(a == p.get("switchTo") for a, p in zip(prim, probes))
    rate = out["r=0.5,g=2.0"]["rate"]
    out["frozen_variant"] = "r=0.3,g=1.0" if rate < 0.10 else "r=0.7,g=3.0" if rate > 0.50 else "r=0.5,g=2.0"
    return out


def margin(game, seat):
    sc = game["scores"]
    return sc[seat] - sum(sc[c] for c in COLOURS if c != seat) / 3


def first(game, seat):
    sc = game["scores"]
    top = max(sc.values())
    tied = [c for c in sc if sc[c] == top]
    return 1 / len(tied) if seat in tied else 0.0


def boot(per_seed, draws=2000):
    seeds = list(per_seed.values())
    rng = random.Random(611)
    m = sorted(statistics.mean(rng.choices(seeds, k=len(seeds))) for _ in range(draws))
    return [m[49], m[1949]]


def screen(probes, r, g, control, arm, complete_only):
    ctl = {(x["seed"], x["seat"]): x for x in control}
    arm_g = {(x["seed"], x["seat"]): x for x in arm}
    rows = []
    problems = []
    for p in probes:
        key = (p["seed"], p["seat"])
        c = ctl[key]
        target = switch(p, r, g)
        if target is None:
            rows.append((key, 0.0, 0.0, None, False))
            continue
        a = arm_g.get(key)
        if a is None:
            rows.append((key, None, None, None, True))
            continue
        ply = p["ply"]
        if a["moves"][:ply] != c["moves"][:ply] or a["moves"][ply] != target:
            problems.append(key)
        seat = p["seat"]
        nxt = COLOURS[(COLOURS.index(seat) + 1) % 4]
        others = [col for col in COLOURS if col not in (seat, nxt)]
        diffs = {"next": a["scores"][nxt] - c["scores"][nxt],
                 "others": statistics.mean(a["scores"][o] - c["scores"][o] for o in others),
                 "own": a["scores"][seat] - c["scores"][seat]}
        rows.append((key, margin(a, seat) - margin(c, seat), first(a, seat) - first(c, seat), diffs, True))
    if problems:
        raise SystemExit(f"arm games do not follow their control up to the switch: {problems[:5]}")
    by_seed = defaultdict(list)
    for row in rows:
        by_seed[row[0][0]].append(row)
    pending = [s for s, rs in by_seed.items() if any(r[1] is None for r in rs) or len(rs) != 4]
    if pending and not complete_only:
        raise SystemExit(f"{len(pending)} seeds incomplete; rerun with --complete-seeds for an interim read-out")
    by_seed = {s: rs for s, rs in by_seed.items() if s not in pending}
    flat = [r for rs in by_seed.values() for r in rs]
    switched = [r for r in flat if r[4]]
    out = {"seeds": len(by_seed), "games": len(flat), "incomplete_seeds_dropped": len(pending),
           "switched": len(switched), "switch_rate": len(switched) / len(flat)}
    m = {s: statistics.mean(r[1] for r in rs) for s, rs in by_seed.items()}
    f = {s: statistics.mean(r[2] for r in rs) for s, rs in by_seed.items()}
    out["primary_margin_delta"] = {"mean": statistics.mean(m.values()), "ci95": boot(m)}
    out["first_place_delta"] = {"mean": statistics.mean(f.values()), "ci95": boot(f)}
    lo, fhi = out["primary_margin_delta"]["ci95"][0], out["first_place_delta"]["ci95"][1]
    out["pass"] = lo > 0 and fhi >= 0
    if switched:
        out["mean_delta_switched_games"] = statistics.mean(r[1] for r in switched)
        out["sd_delta_switched_games"] = statistics.pstdev(r[1] for r in switched)
        for k in ("own", "next", "others"):
            out[f"switched_score_delta_{k}"] = statistics.mean(r[3][k] for r in switched)
        by_colour = defaultdict(list)
        for r in flat:
            by_colour[r[0][1]].append(r)
        out["by_pro_seat"] = {c: {"games": len(rs), "switched": sum(x[4] for x in rs),
                                  "mean_delta_all": statistics.mean(x[1] for x in rs),
                                  "mean_delta_switched": (statistics.mean(x[1] for x in rs if x[4])
                                                          if any(x[4] for x in rs) else None)}
                              for c, rs in sorted(by_colour.items())}
    return out


if __name__ == "__main__":
    cmd = sys.argv[1]
    probes = read(sys.argv[2])
    if cmd == "rates":
        print(json.dumps(rates(probes), indent=1))
    elif cmd == "only":
        r, g = float(sys.argv[3]), float(sys.argv[4])
        with open(sys.argv[5], "w") as f:
            for p in probes:
                if switch(p, r, g) is not None:
                    f.write(f"{p['seed']} {p['seat']}\n")
    elif cmd == "screen":
        r, g = float(sys.argv[3]), float(sys.argv[4])
        print(json.dumps(screen(probes, r, g, read(sys.argv[5]), read(sys.argv[6]), "--complete-seeds" in sys.argv), indent=1))
