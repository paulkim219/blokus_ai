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
