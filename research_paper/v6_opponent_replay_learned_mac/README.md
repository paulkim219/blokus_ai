# v6 replay protocol 7: history over a family learned from earlier games (Mac, 2026-12-16)

Preregistered in [docs/V6_OPPONENT_REPLAY.md](../../docs/V6_OPPONENT_REPLAY.md) at `60061ed6`, before any training game, fit or replay; code `68d81507` (recorded in each manifest). Evaluation: 1,024 fresh seed blocks, 152,000,000–152,001,023 (4,096 decisions), the same for every fit; 128 planning draws (32 nested), 64 scoring draws; Mac CPU, 12 workers, about 7 minutes per fit.

**Question.** In protocol 6, Bayesian history over the *true* held-out family beat the population prior. Does that advantage survive when the planner knows the opponents only from labelled earlier games? Labels are used only to fit. At evaluation the observer infers each seat from public moves.

**Fits.** Each held-out policy is fitted as a 6-band n11 logit on all its decisions in G training games (`engine-rs/examples/v6_league_games.rs`; the hero plays the base prior). Fits: A128 (primary), A32/A64/A256 (nested in sample A), and replicates B128/C128/D128 (independent samples). `fits/` holds each model list and its metadata.

## Verdict

**Primary (A128): pass, at the strong level.** `learned_history_vs_learned_population_own` = **+0.033 [+0.015, +0.051]**. The cost of learning (secondary) is +0.011 [−0.008, +0.029], not significant.

**Replicates: the result depends on the training sample.** Of the three replicates, B128 passes, but C128 and D128 have lower bounds at or below 0. Under the preregistered rule the result is therefore labelled *depends on the training sample*. The four 128-game fits average **+0.022** for history over learned population, and the smallest is C128's +0.009 [−0.012, +0.030]. Against the privileged population prior, learned history is steadier: +0.016 to +0.025 in all four, each with its lower bound at or near 0. Learning from 128 labelled games keeps a real but smaller advantage than A128 alone suggests: about +0.02 per decision, roughly half to two thirds of protocol 6's +0.044.

**Pooled across fits** (computed after the run, descriptive; each decision's value of each fit's pick, paired on the shared blocks; the same move has the same scoring value in every run, checked on every shared candidate):
- the history advantage averaged over the four 128-game fits is **+0.022 [+0.011, +0.033]**;
- A256 minus that average is +0.010 [−0.011, +0.030], so more data may help, but that isn't established.

These intervals are still conditional on the fitted models.

## Results (own scope, 128 draws; gain per decision [95% CI])

| Fit | Learned history vs learned population (primary) | Family history vs learned history (cost of learning) | Learned population vs population | Learned history vs population | Prediction gain (nats/action) | Posterior mass on actual policy |
|---|---|---|---|---|---:|---:|
| A32 | +0.015 [−0.008, +0.035] | +0.043 [+0.022, +0.065] | −0.022 [−0.046, −0.000] | −0.008 [−0.030, +0.013] | −0.063 | 0.675 |
| A64 | +0.017 [−0.003, +0.036] | +0.021 [+0.001, +0.041] | −0.002 [−0.023, +0.019] | +0.015 [−0.007, +0.035] | +0.010 | 0.739 |
| **A128** | **+0.033 [+0.015, +0.051]** | **+0.011 [−0.008, +0.029]** | −0.008 [−0.029, +0.011] | +0.025 [+0.003, +0.045] | +0.044 | 0.774 |
| A256 | +0.032 [+0.013, +0.050] | −0.003 [−0.022, +0.016] | +0.006 [−0.014, +0.026] | +0.038 [+0.018, +0.057] | +0.056 | 0.788 |
| B128 | +0.028 [+0.008, +0.047] | +0.017 [−0.004, +0.037] | −0.009 [−0.031, +0.012] | +0.019 [−0.003, +0.040] | +0.044 | 0.769 |
| C128 | +0.009 [−0.012, +0.030] | +0.020 [−0.000, +0.039] | +0.007 [−0.014, +0.027] | +0.016 [−0.005, +0.035] | +0.044 | 0.768 |
| D128 | +0.019 [−0.000, +0.037] | +0.015 [−0.004, +0.031] | +0.002 [−0.018, +0.021] | +0.021 [−0.000, +0.042] | +0.043 | 0.769 |

For reference, the true family on these blocks (in every run; the A128 figures):
- family history vs population: +0.036 [+0.015, +0.054] (protocol 6: +0.044);
- oracle vs family history: +0.004 [−0.012, +0.020];
- the family posterior's mass on the actual policy: 0.810, and its prediction gain +0.074 nats per action.

**Learning curve.** The cost of learning falls steadily with data: +0.043 at 32 games, +0.021 at 64, +0.011 at 128, −0.003 at 256. The single 256-game sample shows no detectable cost: learned history is indistinguishable from history over the true family and beats the privileged population prior by +0.038 [+0.018, +0.057]. At 32 games the fitted models are worse than knowing the population: the learned posterior predicts worse than its own uniform mixture (−0.063 nats per action).

**Why the replicates differ.** The four 128-game fits predict equally well: the same prediction gain (0.043–0.044), posterior mass (0.768–0.774) and held-out fit quality (`fits/*.meta.json`, 0.05–0.08 nats per action short of the truth). Most of the spread in the primary comparison comes from the learned-population baseline (−0.009 to +0.007 against the true prior), not from history. The replicates share evaluation blocks and streams, so their differences reflect the training samples. But planning value is noisier than prediction quality: fits that are equally good at prediction still differ by up to ±0.012 per decision in what they are worth for planning.

**Fit quality** (fitted minus true log-likelihood per action on the feasibility test games, the three policies): A32 −0.34/−0.44/−0.35; A64 −0.14/−0.15/−0.16; A128 −0.07/−0.08/−0.06; A256 −0.04/−0.04/−0.03; B/C/D128 −0.05 to −0.08.

**At 32 draws (A128, descriptive):** primary +0.025 [−0.005, +0.053]; cost of learning +0.014 [−0.015, +0.042].

## Checks

- **Identity gate** (before any primary replay; `identity_gate/`): with the true policies supplied as the fitted family, `learned_population` equalled `population` and `learned_history` equalled `family_history` exactly, in planning vectors, nominees and posteriors, on 32 of 32 decisions (blocks 152,900,000–007).
- **Lineup identity:** held on 432 of 432 identical-opponent decisions in every run.
- **Validation:** all rows passed (valid posteriors, finite gains, candidate lists).

## Decision

By the preregistered rule, the primary passes and the next step is **protocol 8, unlabelled learning (EM)**. The result carries the label *depends on the training sample*. So protocol 8 should:
- use 256 games as its primary amount (the one 256-game sample showed no detectable cost); or
- keep 128 games and average over several training samples, since a single 128-game sample is not reliably enough.

## Scope

A synthetic league of three stochastic softmax policies from the same feature-linear family as the fitter, the friendliest case for learning. Per-decision gains, not full-game strength; nothing here is measured against Pentobi.

Files:
- `runs/<fit>/manifest.json` and `summary.json` for all seven fits;
- `runs/A128/blocks.jsonl.gz`, per-block rows for the primary (the other runs are reproducible from `fits/` and the code commit);
- `fits/`: the fitted families, their metadata, and `TRUE.json` for the identity gate;
- `identity_gate/`;
- `chain.sh` and `chain.log`.
