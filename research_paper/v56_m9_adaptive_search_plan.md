# v5.6 M9: adaptive search allocation — stage A plan (written 2026-12-18, before any stage A trace was read)

Proposed by Paul on 2026-12-18 after M8 (about +0.5–0.6 points per search doubling at pro; 300-seed screens detect only
about +1.17): first find out whether `v5.5e-pro` can recognise when more search will not change its decision, offline,
before any full-game test. M9 is distinct from the fixed per-move iteration schedules already tested (S2/N20 `iterationShape`
nulls), which ignore the position.

**Tool:** `engine-rs/examples/m9_trace.rs`, using `Engine::search_observed` (new; `Engine::search` is unchanged and
replays M7c's control games move for move, 4/4 on seed 108,600,000). For each of Blokee's decisions in archived games,
one search with the early exit off records the root at 1/32 steps of the standard budget up to 2×, then 3×, 4×, 6× and 8×.
Because no iteration depends on the budget, each snapshot is exactly the search that would stop there: in the pilot
(12 games, 180 searched decisions) the 1× snapshot's leader equalled a normal search (early exit on, same rng) 180/180.

**Positions:** Blokee's decisions in M7c's `v5.5e-pro` control games (Pentobi L7):
- **development set:** seeds 108,600,000–049 (200 games, about 3,000 searched decisions);
- **held-out set:** seeds 108,600,050–099 (200 games), used only to validate the stage B rule once it is fixed.

Config: M7c's `control.json` (Mac CPU network, one thread per search), 10 searches at once. About 2.2 h per set.

**Reference decision:** the 8× leader, a proxy for the better move (M8: more search wins points). Also reported: agreement
with the 2× and 4× leaders.

**Stage A measurements (development set):**
1. How often the leader at 25 / 50 / 75 / 100 / 200% differs from the 100%, 200% and 8× leaders, by own move (0-based)
   and phase.
2. Whether instability is predicted by, at the checkpoint: the visit share and visit gap of the leader, the value gap
   between the top two, the leader's prior, and leadership changes over the last 25% of iterations.
3. Savings: iterations a stop rule would save on stable positions, and the existing early exit's savings as the baseline
   (it stops when the runner-up cannot catch up even with all remaining iterations).
4. Where extra search changes decisions most (own move, phase).

**Stage B (after stage A is read):** one adaptive rule at equal average iterations (spend less on settled positions,
more on uncertain ones), chosen on the development set and validated on the held-out set by agreement with the 8×
reference compared with the fixed budget. Only a rule that improves agreement on the held-out set goes to games; its
game test is a separate preregistration sized from M8's variance.

## Stage B rules frozen (2026-12-18 12:55 CT, after the development set, before the held-out trace was read)

Rules in [v56_m9_stageb_rules.json](v56_m9_stageb_rules.json), simulated by `ml/m9_stageb.py`. Cost is estimated
**time** (iterations × ms per iteration by own move, from the archived games of the same seeds; ms per iteration falls
from about 50 µs at own move 3 to under 1 µs at 19), because games run at equal wall time; equal iterations is reported too.

- **primary:** stop at the first 1/32 checkpoint from 0.25× where (top raw visits − second) / √iterations ≥ 67.66, or
  where the existing early exit fires against a 2× cap; otherwise stop at 2×. θ sets mean time equal to the incumbent's.
  Chosen from 16 configurations (lead as a fraction or a z-like statistic; from 0.25× or 0.5×; cap 1.5/2/3/4×). The
  in-sample best (cap 4×, 71.9%) used the coarse 3×/4× checkpoints, which a real search would not have; the 2× cap
  (71.6%) is simulated exactly on the fine grid, so it was taken instead (the difference is within noise).
- Two diagnostics, not decision rules: **adaptive_equal_iterations** (same family, cap 1.5×, equal mean iterations: the
  adaptive part alone) and **fixed_schedule** (best two-phase fixed budget at equal time, 0.75× to own move 9 then
  1.81×: the reallocation-to-cheap-late-moves part alone, the kind of schedule S2/N20 tested).

Development set (3,051 decisions, 50 seeds), agreement with the 8× leader, incumbent 69.5%:
primary 71.6%, +2.1 pp [+1.1, +3.1] (5-fold CV by seed of the selection: +2.2 [+1.0, +3.4]); adaptive at equal
iterations +1.7 [+0.8, +2.7] (time ×0.96); fixed schedule +1.8 [+0.7, +2.9], but it loses agreement on own moves 3–7
(62.0 → 59.5% on 4–7), where the primary gains (62.0 → 63.5%). On the incumbent's own budget–agreement curve, +2.1 pp
corresponds to about ×1.24 compute, roughly +0.17 points at M8's 0.55 per doubling.

**Held-out decision rule:** the primary passes stage B if its agreement gain over the incumbent on the held-out set
(seeds 108,600,050–099) has a seed-bootstrap 95% lower bound above 0 at a time ratio within ±2% of 1. Passing makes it a
candidate only; whether a gain of this size is worth a game test is a separate decision (M8: +0.2 points needs on the
order of 10,000 seeds per arm).

**Result (2026-12-18 14:05 CT):** held-out +2.5 pp [+1.5, +3.6] at time ×1.002: stage B PASS. Write-up:
[v56_m9_adaptive_search_mac/README.md](v56_m9_adaptive_search_mac/README.md).

## Amendment 1 (2026-12-18 15:45 CT; header time corrected, first written as 16:20): engine rule and measured time

The rule is now an engine option, `time.adaptiveStop` {cap, z, minFraction, checks} (off when absent; `Engine::search`
without it is unchanged: 3,051 + 3,028 decisions identical to the traces' 1× leaders). With it the engine reproduces the
simulation exactly (3,028/3,028 held-out moves) once positions with a single legal move are handled as the simulation
did (`v5.5e-pro`'s early exit never fires with fewer than two opened children, so it spends the full budget on forced
moves; noted for M10).

Measured wall time (`examples/m9_check.rs`: both configs back to back per decision, 10 at once) broke the ±2% condition:
held-out time ×1.031 at θ = 67.66 (simulation ×1.002). Causes: ms per iteration from the archived games understate the
late moves' share; the real early exit checks every 64 iterations, not every 1/32 of the budget, so the incumbent stops
slightly sooner; longer searches cost slightly more per iteration. The held-out pass above therefore was not at equal
time.

Recalibration on the development set only: θ = 63 measured ×0.985 [0.953, 1.016] (agreement 69.5 → 71.2%); the
simulation with measured ms per iteration (offset +0.018 to the measurement) puts equal time at **θ = 65**, frozen as
`primary_engine`. One more held-out run (the held-out set has been read once, for θ = 67.66): pass if the agreement gain
has a seed-bootstrap lower bound above 0 and measured time is within ±2% of the incumbent.

**Amendment 1 result (2026-12-18 15:55 CT; first written as 16:45):** held-out, engine with θ = 65: agreement with 8× 68.4 → 70.4%,
**+2.1 pp [+1.1, +3.1]**; measured time ×1.006 [0.977, 1.038]; moves equal to the simulation 3,028/3,028. PASS.
