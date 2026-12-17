# v6 protocol 10, stage B pilot: does knowing who sits where change Blokee's move? (Mac, 2026-12-17)

Planned in [docs/V6_OPPONENT_REPLAY.md](../../docs/V6_OPPONENT_REPLAY.md) and committed with the code at `00d670ed`, before any pilot decision. A pilot: its gains are estimates for sizing, not a test.

**Setup.**
- **Decision:** the Blokee seat's sixth own move in 128 archived protocol-10 games (held-out seeds 156,000,002–095, four rotations each). Beliefs come from exactly the first five placements of each opponent.
- **Candidates:** the four top candidates of a v5.2 search at budget 300.
- **Simulation table:** each candidate simulated under all six L1/L4/L7 assignments with the fitted seat-aware level models (training seeds only; the engine's scoring matches the Python fit to 1e-14). 512 draws per cell, common random numbers.
- **Planners:** population (uniform weights), history (posterior), oracle (true assignment).
- **Real test:** wherever the planners disagree, each chosen move is played out against real Pentobi 31.0 L1/L4/L7 processes (`blokee-pentobi --mode continue`), 4 paired reps; 16 reps on a subset. The same job reruns identically, so the pairing is exact.

**Compute:** about 31 minutes of the approved hour:
- 1 min primary planning;
- 7 min of continuations (436 playouts);
- 6 min secondary planning;
- 18 min for two deeper planning-only checks.

## Real-Pentobi results (pilot estimates)

| Points per scheduled decision (agreements = 0) [95% CI, 32 seed blocks] | Gain | Disagreement rate | Gain per disagreement |
|---|---|---|---|
| History − population | −0.19 [−0.53, +0.16] | 11.7% (15) | −1.6 |
| Oracle − population | −0.41 [−0.93, +0.04] | 21.1% (27) | −1.9 |
| Oracle − history | −0.22 [−0.61, +0.09] | 12.5% (16) | −1.8 |

All three intervals include zero, so the real-Pentobi result is inconclusive. Nothing suggests a gain.

## Variance and timing

- **A continuation takes 9.6 s** (10 parallel). Planning takes 5 s per position at 512 draws.
- **Within-position variance dominates.** For history − population, the paired difference has variance 121 per rep (SD about 11 points); for oracle − population, 159. Between-position variance of the conditional effect is 22 and 10.
- **Pairing barely helps.** The paired variance about equals the sum of the two unpaired variances: once the moves differ, Pentobi's continuations diverge even under common seeds.
- **Reps behave independently:** on the 16-rep subset, variance estimated from 4-rep blocks (63, 120) and from all 16 reps (71, 131) agree.
- **Planning is noisy at 512 draws.** The population planner's choice from even versus odd draws agrees on only 79% of decisions (history 70%, oracle 67%), so many pilot disagreements were simulation noise between near-tied candidates.

## The decisive check: identification's value inside the simulator

Planning is cheap, so the same 128 decisions were re-planned with more draws. Each planner chooses on half the draws, is scored on the other half under the true assignment, and the two halves are averaged. This is the gain the planners would get if the level models were exactly right. It is a simulator estimate, not a bound: real opponents could produce larger or smaller effects.

| Points per scheduled decision [95% CI] | 4 candidates, 512 draws | 4 candidates, 4,096 draws | 8 candidates, 2,048 draws |
|---|---|---|---|
| History − population | −0.001 [−0.056, +0.063] | **+0.026 [+0.003, +0.053]** | +0.038 [−0.005, +0.095] |
| Oracle − population | +0.010 | +0.017 | +0.034 |
| Oracle − history | +0.011 | −0.009 | −0.004 |
| H/P disagreement rate | 11.7% | 13.3% | 17.2% |
| Best − second candidate (true assignment) | 1.27 | 1.22 | 0.97 |

At 4,096 draws:
- planner choices are stable (population 95%, history 85%, oracle 81% even/odd agreement);
- history and oracle choose the same move on 125 of 128 decisions, although history's most likely seating is fully correct on only 87 of 128 (68%): **the chosen move is insensitive to seating**, rather than identification being complete;
- but knowing the assignment changes the move on only about one decision in eight, and gains about 0.2 points when it does.

**Even in its own world, the planning value is about +0.03 points per decision.** Widening to 8 candidates raises it to about +0.04. Planners then pick a move outside v5.2's top four on about a quarter of decisions.

## Power

Detection takes the same scheduled decisions, so overnight power is set by the real continuations' noise. The calculation uses variance per scheduled decision ≈ q · (between + within / C), with cost per position = a new protocol-10 game (20 s) + planning + continuations, on 10 threads.

| 9-hour budget | Positions | 80%-power detectable effect |
|---|---|---|
| History − population, C = 2 | about 9,500 new games | 0.090 points per decision |
| History − population, C = 4 | about 7,600 | 0.080 |
| Oracle − population, C = 4 | about 7,600 | 0.104 |
| Archive only (672 positions), C = 16 | 672 | 0.20 |

**An overnight run can detect about 0.08 points per decision. The simulator estimates +0.026 to +0.038,** so 80% power at +0.026 needs about 80,000 positions, about 80 hours. Fewer continuations per position help only up to the point where generating games dominates. C = 2–4 is optimal, as you expected (more positions, few continuations).

## Reading

**Verdict (Paul, 2026-12-17): identification demonstrated, planning benefit unproven, further testing uneconomical.** Stage B is closed: no overnight run.

By the stated criteria the pilot is **"wide intervals: inconclusive, reassess the cost"**. The simulator check sharpens the reason:
- **Seating rarely changes the chosen move.** History's full seating is right on only 68% of decisions, yet its move matches the oracle's on 98% (4,096 draws).
- **Among the moves v5.2 considers, the right one rarely depends on who sits where.** The value is a few hundredths of a point per decision, which real-Pentobi replay cannot resolve on the Mac.
- **The real-Pentobi point estimates lean negative,** especially oracle − population (−0.41 [−0.93, +0.04]). If anything, model-tailored moves may be worse against the real engines than the model predicts. That points at simulator fidelity (n11 level models as Pentobi stand-ins, v5.2's prior as Blokee's own rollout policy), not at identification.

**Not shown:** a full-game effect. If about +0.03 per decision held over the roughly 15 decisions after identification, it would be about +0.4 points per game. That is also below what game-level matches can resolve cheaply.

**Later moves (Paul's rescoring, 2026-12-17).** With the same split-draw method on the archived 512-draw tables at own moves 7–10, history − population averaged −0.007 [−0.033, +0.016] points per decision: little sign of a larger late-game opportunity.

Files:
- `readout.json` (real continuations, secondary disagreement rates, power grid);
- `ceiling.json` (in-simulator values);
- `plan-*.jsonl.gz`, `results.jsonl.gz`;
- `models.json.gz` and `models.check.json`;
- `chain.sh`, `chain.log` and `logs/`.
