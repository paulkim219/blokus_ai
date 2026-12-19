# v5.6 M11: search changes by equivalent compute — results (Mac, 2026-12-18)

Plan: [v56_m11_search_changes_plan.md](../v56_m11_search_changes_plan.md) (amendment 1: independent reference).
Development set: M7c control games, seeds 108,600,000–049, 3,051 searched Blokee decisions. Each run is
`examples/m9_check.rs` (unchanged `v5.5e-pro` and the candidate, back to back per decision, 10 threads), scored by
`ml/m11_eval.py`. Equivalent compute: the time unchanged `v5.5e-pro` needs to reach the candidate's agreement with the
reference move, divided by the candidate's time; above 1 beats extending `v5.5e-pro`'s search. Points ≈ 0.55 × log2.

## First batch, scored against the M9 reference (invalid; kept for the record)

Reference: the 8× leader of the M9 trace (rng stream 31, the stream the incumbent's searches also use). `dev-eval.json`.

| Run | Agreement (1× incumbent 69.5%) | Time | Equivalent compute |
|---|---:|---:|---:|
| calib-1.5x (`v5.5e-pro` at 1.5×) | 73.4% | ×1.502 | ×0.98 [0.96, 0.98] |
| **rng32 (unchanged `v5.5e-pro`, rng stream 32)** | **63.8%** | ×1.008 | **×0.52** |
| icap-12-3 | 66.0% | ×0.993 | ×0.66 [0.58, 0.78] |
| icap-8-2 | 63.8% | ×0.988 | ×0.53 |
| icap-24-6 | 64.6% | ×1.020 | ×0.56 |
| root-widen | 61.9% | ×0.978 | below range |
| pcap-8 | 64.9% | ×0.999 | ×0.59 [0.52, 0.67] |
| pcap-16 | 64.4% | ×1.005 | ×0.55 |
| pcut-64 | 69.5% | ×1.000 | ×1.00 (no effect: the cutoff counts rollout steps from the leaf and almost never reaches 64) |

The rng-only control shows the bias: the incumbent's searches are prefixes of the reference search, so any search on
another path loses about 6 points of agreement whatever its quality.

## First batch against an independent reference (amendment 1)

Reference: the 8× leader of a second trace on rng stream 32 (`dev-trace32.jsonl`, not committed: 95 min to regenerate
with `M9_PURPOSE=32 m9_trace`). `dev-eval-ref32.json`.

| Run | Agreement (1× incumbent 63.9%) | Difference | Time | Equivalent compute | ≈ points |
|---|---:|---:|---:|---:|---:|
| calib-1.5x | 65.7% | +1.8 [+0.9, +2.6] | ×1.502 | ×0.94 [0.86, 0.98] | −0.05 |
| M9 adaptive rule (z 63, `tmp/mac-m9b/dev-z63`) | 64.8% | +0.9 [+0.1, +1.7] | ×0.985 | **×1.25 [1.02, 1.44]** | +0.18 |
| icap-12-3 | 64.7% | +0.8 [−0.5, +2.3] | ×0.993 | ×1.23 [0.89, 1.55] | +0.16 |
| icap-8-2 | 62.9% | −1.0 [−2.8, +0.8] | ×0.988 | ×0.84 [0.61, 1.14] | −0.14 |
| icap-24-6 | 63.3% | −0.6 [−1.7, +0.6] | ×1.020 | ×0.85 [0.65, 1.10] | −0.13 |
| root-widen | 61.7% | −2.2 [−3.9, −0.5] | ×0.978 | ×0.66 [0.53, 0.90] | −0.33 |
| pcap-8 | 63.6% | −0.3 [−1.3, +0.8] | ×0.999 | ×0.90 [0.69, 1.19] | −0.08 |
| pcap-16 | 63.4% | −0.5 [−1.9, +0.8] | ×1.005 | ×0.87 [0.65, 1.17] | −0.11 |

(rng32 is omitted here: it shares the new reference's stream and so gets the prefix advantage instead.)

Reading:
- The calibration reads slightly low (×0.94; time per iteration grows a little in longer searches, and the
  independent-reference curve is flatter, so interpolation is noisier). Treat equivalent compute as accurate to about
  ±5% before sampling error.
- The M9 adaptive rule survives the independent reference on the development set (×1.25, lower bound 1.02).
- No search change passes the decision rule (development lower bound > 1). The narrower interior window 12 + 3√N is the
  only one with a point estimate above 1; root widening is clearly worse; rollout candidate counts are neutral.
- The curve is flatter against an independent reference (+1.8 points of agreement from 1× to 1.5×), so CIs are wide:
  about ±30% on equivalent compute with 3,051 decisions.

## Second batch and controls (development, independent reference; `dev-eval-ref32-b2.json`)

| Run | Agreement (63.9%) | Difference | Time | Equivalent compute |
|---|---:|---:|---:|---:|
| rng33 (unchanged `v5.5e-pro`, rng stream 33) | 63.5% | −0.4 [−1.8, +1.0] | ×1.003 | ×0.88 [0.66, 1.21] |
| icap-12-3 (from batch 1) | 64.7% | +0.8 [−0.5, +2.3] | ×0.993 | ×1.23 [0.89, 1.55] |
| icap-16-3 | 64.2% | +0.3 [−1.0, +1.8] | ×0.999 | ×1.05 [0.80, 1.42] |
| icap-10-3 | 64.1% | +0.2 [−1.2, +1.8] | ×0.994 | ×1.05 [0.78, 1.43] |
| icap-12-4 | 63.3% | −0.6 [−1.8, +0.7] | ×1.001 | ×0.87 [0.65, 1.13] |

The rng-only control scores ×0.88: an identical engine on another stream lands anywhere in about ×0.7–1.2 on this
set. Interior windows between 10 + 3√N and 16 + 4√N are indistinguishable from the control (none of them changes time
measurably either, so the 90-edge scan is not where window size pays). Wider (24 + 6√N) and much narrower (8 + 2√N) look
slightly worse but are also within noise; root widening is the only clear loss.

## M9 adaptive rule on held-out, independent reference (`heldout-eval-ref32.json`)

| Run | Agreement (1× 62.2%) | Difference | Time | Equivalent compute | ≈ points |
|---|---:|---:|---:|---:|---:|
| engine rule `time.adaptiveStop` z 65 (`tmp/mac-m9b/heldout-z65`) | 64.0% | +1.8 [+0.8, +2.8] | ×1.006 | **×1.34 [1.16, 1.58]** | +0.23 |
| frozen stage-B threshold 67.66 (`heldout-check`) | 64.2% | +2.0 [+1.1, +3.0] | ×1.031 | ×1.40 [1.20, 1.58] | +0.26 |

## Conclusion so far

- The M9 adaptive stop rule is the one robust gain: it passes on both sets against a reference its searches do not
  share (development ×1.25 [1.02, 1.44], held-out ×1.34 [1.16, 1.58]), ≈ +0.2 points by M8's rate.
- No config-level search change passes: interior window size and rollout candidate counts are flat around the
  current values; root widening loses. Nothing goes to held-out.
- Sensitivity: one run of 3,051 decisions resolves about ±30% of equivalent compute. Smaller effects (±10%) would need
  about ten times the decisions (the M7c archive has 800 seeds; each new set needs two traces, ~95 min each).

## Pentobi level 9 reference (M11b, preregistered: [v56_m11_pentobi_reference_preregistered.md](../v56_m11_pentobi_reference_preregistered.md))

Night of 2026-12-18/19 (`engine-rs/scripts/mac-m11b-night.sh`, log `night.log`): Pentobi 31.0 level 9 (`reg_genmove`,
one thread, book) labelled 12,881 searched decisions: sets A (3,051), B (3,028), C (3,042), D (3,026), and E (734, the
first games of seeds 108,600,200–249 by the 10:00 deadline). All labels mapped to legal moves. Each set has paired
timed runs of unchanged `v5.5e-pro` vs the adaptive rule (z 65) and vs `icap-12-3`. `pentobi-eval-pooled.json`.

**Primary (pooled, 12,881 decisions): FAIL by the preregistered rule.** Equivalent compute is undefined (the
candidate's agreement lies outside the incumbent's curve in most bootstrap samples), so the fallback applies:

| Run | Agreement with Pentobi L9 (incumbent 1× 37.3%) | Difference | Time |
|---|---:|---:|---:|
| adaptive rule (z 65) | 37.5% | +0.2 [−0.3, +0.5] | ×1.009 |
| icap-12-3 | 37.1% | −0.2 [−0.7, +0.3] | ×0.991 |

**But the reference cannot see search at all.** `v5.5e-pro`'s own agreement with Pentobi barely moves across an
eightfold budget range (pooled, seed bootstrap):

| Budget | 0.5× | 1× | 1.5× | 2× | 3× | 4× |
|---|---:|---:|---:|---:|---:|---:|
| Agreement | 37.05% | 37.34% | 37.26% | 37.29% | 37.34% | 37.42% |
| vs 1× | −0.29 [−0.74, +0.14] | — | −0.08 | −0.05 | +0.00 | +0.08 [−0.40, +0.58] |

M8 measured about +0.6 points per doubling of search in games, so a 4× budget is worth more than a point, yet it moves
Pentobi agreement by +0.1 pp. The method check fails accordingly (`calib-1.5x` on set A: ×0.63 [0.36, 0.88]). By
phase, more search moves `v5.5e-pro` *away* from Pentobi at own moves 0–5 (1× 27.0% → 4× 25.5%) and 15–21 (54.9% →
53.9%) and toward it at 9–14 (30.7% → 32.3%, 42.0% → 43.0%): extra search refines `v5.5e-pro`'s own judgement, which
in the opening and endgame differs systematically from Pentobi's.

Per set, the adaptive rule's agreement difference is −0.2 (A), +0.6 (B), −0.4 (C), +0.4 (D), +0.6 (E), all CIs
spanning 0.

**Reading:** the preregistered verdict is FAIL (not confirmed), but the test had no sensitivity: agreement with
Pentobi level 9 does not respond to any change in `v5.5e-pro`'s search budget, including the ones known to gain
strength in games. It neither confirms nor refutes the rule. Offline, the evidence for the rule remains the two
independent-stream `v5.5e-pro` references (×1.25 development, ×1.34 held-out); only a game test can settle it.

### How low is 37%? Pentobi against itself (2026-12-19)

Pentobi level 9 re-labelled set A's first 25 seeds (1,534 decisions) with a different random seed
(`M11_PENTOBI_SEED_OFFSET=7777777`, `pentobi-L9-A-seed2.jsonl`, not committed). Same positions, `v5.5e-pro` at 1× for
comparison:

| Own move | n | L9 vs L9: same move | same piece | `v5.5e-pro` vs L9: same move | same piece |
|---|---:|---:|---:|---:|---:|
| 3–5 | 300 | 48.7% | 59.3% | 27.0% | 36.3% |
| 6–8 | 300 | 52.7% | 60.0% | 29.7% | 40.7% |
| 9–11 | 300 | 52.0% | 58.3% | 30.7% | 40.7% |
| 12–14 | 299 | 65.6% | 73.2% | 42.8% | 52.2% |
| 15–17 | 246 | 67.5% | 78.5% | 53.3% | 64.2% |
| 18–20 | 89 | 86.5% | 95.5% | 73.0% | 86.5% |
| all | 1,534 | **58.6%** | 67.1% | **38.2%** | 48.5% |

Pentobi level 9 repeats its own choice only 59% of the time (49–53% before own move 12), so about 41% of its labels
are effectively one of several moves it rates almost equally. `v5.5e-pro` matches it at about two thirds of that
ceiling. Over all 12,881 labelled decisions (median 133 legal moves), `v5.5e-pro` and Pentobi pick a piece of the
same size 78% of the time and overlapping cells 59% of the time.
