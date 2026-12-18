# v5.6 M9: adaptive search allocation, stages A and B (Mac, 2026-12-18)

Plan: [v56_m9_adaptive_search_plan.md](../v56_m9_adaptive_search_plan.md) (stage A plan `b72dd5a0`, before any trace;
stage B rules frozen in `58ebcdb2`, before the held-out trace was read). Offline only, no games. Tool:
`engine-rs/examples/m9_trace.rs` (binary built at `b72dd5a0`); analysis `ml/m9_analyse.py` (stage A) and
`ml/m9_stageb.py` (stage B). Traces: `dev.jsonl.gz`, `heldout.jsonl.gz` (one line per Blokee decision).

Positions: every Blokee decision in M7c's `v5.5e-pro` control games against Pentobi L7. Development set: seeds
108,600,000–049 (3,051 searched decisions, 200 games). Held-out set: 108,600,050–099 (3,028, 200 games). One search per
decision, early exit off, root recorded at 1/32 steps of the standard budget (62,641 iterations) to 2×, then 3×, 4×, 6×, 8×.
Validity: the 1× snapshot's move equals a normal search (early exit on, same rng) 123/123 (dev) and 122/122 (held-out);
the grid estimate of the early exit's savings (25.2% / 25.5%) matches the normal searches (25.8% / 25.3%).
Reference for "the better decision": the 8× leader.

## Stage A (development set; the held-out set agrees to within about 1–2 pp)

**How often more search changes the move** (share of decisions whose leader differs):

| Own move | n | 0.25× vs 1× | 0.5× vs 1× | 0.75× vs 1× | 2× vs 1× | 1× vs 8× | 2× vs 8× |
|---|---:|---:|---:|---:|---:|---:|---:|
| all | 3,051 | 23.6% | 14.0% | 6.9% | 15.0% | 30.5% | 23.8% |
| 3 | 200 | 35.0% | 22.5% | 12.0% | 20.0% | 43.5% | 33.0% |
| 4–7 | 800 | 28.5% | 16.5% | 8.6% | 18.4% | 38.0% | 30.4% |
| 8–11 | 799 | 29.5% | 18.4% | 8.5% | 19.8% | 37.9% | 29.7% |
| 12+ | 1,252 | 14.9% | 8.3% | 4.1% | 9.0% | 18.9% | 14.3% |

**Predicting a later change** (AUC for "the leader at checkpoint is not the 1× leader"):

| At | Changed | Visit gap | Visit share | Value gap | Prior | Led since | Recent changes |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.25× | 23.6% | 0.79 | 0.79 | 0.71 | 0.63 | 0.62 | 0.53 |
| 0.5× | 14.0% | 0.84 | 0.82 | 0.77 | 0.62 | 0.65 | 0.55 |
| 0.75× | 6.9% | 0.90 | 0.86 | 0.81 | 0.60 | 0.70 | 0.59 |

- The **visit gap** between the top two moves is the best single predictor. Recent changes of leader carry almost no
  information beyond it.
- **The existing early exit** saves about 25% of iterations with an identical decision. Simple stop rules on top of it
  (leader's share ≥ s and stable for the last half or quarter) save 34–62% but change 2.5–14% of decisions and *lower*
  agreement with 8× (62.6–68.3% against 69.5%): stopping early alone loses; the savings have to be spent elsewhere.
- **Where extra search changes the decision:** own moves 3–11 (1× agrees with 8× on 56–62%), far less from move 12 on
  (81%).
- **Cost per iteration varies about 100×** across the game (archived ms / iterations): about 50 µs at own move 3,
  29 µs at 7, 15 µs at 11, 8 µs at 15, under 1 µs at 19. Equal iterations and equal time are very different constraints.

## Stage B

Rule (`ml/m9_stageb.py`): search in 1/32 steps; stop at the first checkpoint where the existing early exit fires against
a larger cap (runner-up raw visits + remaining iterations to the cap < leader's), or, from 0.25× on, where
(top raw visits − second) / √iterations ≥ θ; otherwise stop at the cap. θ makes the mean cost equal to the incumbent's
(fixed 1× with the early exit). Chosen on the development set among 16 configurations; the frozen **primary** is cap 2×,
θ = 67.66, at equal estimated time. Diagnostics: the same family at equal *iterations* (cap 1.5×, θ = 78.67: the adaptive
part alone), and the best fixed two-phase budget at equal time (0.75× to own move 9, 1.81× after: a fixed schedule).

| Rule | Set | Agree 8× (incumbent → rule) | Gain [95% CI, seed bootstrap] | Time | Iterations | Equivalent compute |
|---|---|---|---|---:|---:|---:|
| **primary** | dev (in-sample) | 69.5 → 71.6% | +2.1 pp [+1.1, +3.1] | ×1.000 | ×1.079 | ×1.24 |
| **primary** | **held-out** | **68.4 → 70.9%** | **+2.5 pp [+1.5, +3.6]** | ×1.002 | ×1.066 | **×1.26** |
| adaptive, equal iterations | held-out | 68.4 → 70.3% | +2.0 pp [+1.1, +2.8] | ×0.959 | ×0.995 | ×1.20 |
| fixed schedule | held-out | 68.4 → 69.9% | +1.5 pp [+0.7, +2.4] | ×1.010 | ×1.298 | ×1.14 |

Selection check: 5-fold cross-validation by seed of the whole selection on the development set gave +2.2 pp [+1.0, +3.4].
"Equivalent compute" is the budget at which the incumbent's own budget–agreement curve (early exit at budget s) reaches
the rule's agreement, as a cost ratio.

By own move, held-out (agreement with 8×, incumbent → primary; time share): 3: 60.0 → 60.5% (×0.91); 4–7: 60.2 → 62.4%
(×0.97); 8–11: 63.0 → 66.3% (×1.05); 12+: 78.5 → 81.1% (×1.13). The fixed schedule instead loses on moves 3–7
(60.2 → 58.2% on 4–7) and gains late.

**Stage B result: PASS** under the frozen criterion (held-out lower bound +1.5 pp > 0 at time ×1.002).

## Engine rule and measured time (amendment 1, same day)

The rule is the engine option `time.adaptiveStop` `{"cap": 2, "z": 65, "minFraction": 0.25, "checks": 32}` (absent =
off; `Engine::search` without it reproduces all 6,079 traced 1× decisions). `examples/m9_check.rs` runs incumbent and
adaptive back to back at every decision (archive: `engine-check/`).

- The engine reproduces the simulated rule move for move (3,028/3,028 held-out, 3,051/3,051 development) once forced
  moves (one legal move) stop as simulated; `v5.5e-pro` itself never early-exits a forced move (fewer than two opened
  children), spending its full budget on 1.8% of searched decisions (an M10 item).
- **Measured time broke the simulation's equal-time claim:** at θ = 67.66 the held-out time was ×1.031 (simulated
  ×1.002): archived ms per iteration understate the late moves' share, the real early exit (checked every 64
  iterations) stops the incumbent slightly sooner than the 1/32 grid, and longer searches cost a little more per
  iteration. The table above is therefore at about +3% time.
- Recalibrated on the development set from measured time (θ = 63: ×0.985 [0.953, 1.016]) to **θ = 65**, then one
  more held-out run:

| Engine, held-out (3,028 decisions) | Agree 8× | Gain [95% CI] | Measured time [95% CI] |
|---|---|---|---|
| θ = 67.66 (simulation's rule) | 68.4 → 70.9% | +2.5 pp | ×1.031 |
| **θ = 65 (frozen, amendment 1)** | **68.4 → 70.4%** | **+2.1 pp [+1.1, +3.1]** | **×1.006 [0.977, 1.038]** |

By own move at θ = 65 (time; agreement): 3: ×0.92, 60.0 → 60.5%; 4–7: ×0.96, 60.2 → 61.6%; 8–11: ×1.04, 63.0 → 65.7%;
12+: ×1.14, 78.5 → 80.9%. At equal measured time the gain is about ×1.2 compute equivalent, roughly **+0.15 points**.

## Reading

- `v5.5e-pro` can tell settled positions from unsettled ones: the visit gap at a quarter of the budget already ranks them
  with AUC 0.79. A rule that stops settled searches and extends unsettled ones (up to 2×) matches the 8× move about 2.5 pp
  more often at the same time, on positions it was not tuned on.
- Most of the gain is adaptive, not a schedule: at equal iterations it keeps +2.0 pp, and it gains on every phase,
  including moves 4–7, which M8 found carry most of the decisive differences. A fixed schedule gets its smaller gain by
  moving time to cheap late moves at the cost of moves 3–7.
- **Size:** ×1.26 compute equivalent, about **+0.18 points** at M8's 0.55 per doubling. Scaling Paul's M8 figure (4,550 seeds per
  arm for +0.3 at 80% power), a game test needs about 10,000 seeds per arm for +0.2 and 12,600 for +0.18; a 300–800-seed
  screen cannot see it.
- Caveats: agreement with the 8× move is a proxy; the points figure assumes that agreement gained by reallocation is
  worth what agreement gained by a larger fixed budget is worth. The positions come from the incumbent's own games, so
  a rule that changes moves also changes later positions, which this cannot see. Time is estimated from iterations ×
  ms per iteration by own move, not measured; an engine implementation also checks the rule every 64 iterations rather
  than every 1/32 of the budget.
- This is a filter that works: it ranked three ideas (primary > adaptive at equal iterations > fixed schedule) at a cost of
  about 2.6 hours of Mac time and no games, and it is reusable for any change that only alters when a search stops.
