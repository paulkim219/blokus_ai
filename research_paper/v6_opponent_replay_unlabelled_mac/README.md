# v6 replay protocol 8: history over a family discovered from unlabelled games (Mac, 2026-12-16)

Preregistered in [docs/V6_OPPONENT_REPLAY.md](../../docs/V6_OPPONENT_REPLAY.md) at `f80ced3b`, before any protocol-8 training game, fit or replay. Fitter `a5e8ab79`, read-out `0ce16503`, replay code unchanged from protocol 7 (`68d81507`, recorded in each manifest).

Evaluation: 1,024 fresh seed blocks, 155,000,000–155,001,023 (4,096 decisions), the same for every run; 128 planning draws (32 nested), 64 scoring draws; Mac CPU, 12 workers, about 8 minutes per run.

**Question.** Protocol 7 fitted the held-out family from *labelled* games. Can the planner still profit when the training games carry no opponent labels and the three policies must be discovered as a mixture?

**Fits.** Four independent samples of 256 games (S1–S4 = 154,00{0,1,2,3},000–255). On each sample:
- **U_k (unlabelled):** EM over a mixture of three 6-band n11 logits, one latent type per seat-game, fixed 1/3 weights, 8 Dirichlet restarts, selected by training likelihood, components ordered by total responsibility. No label is used.
- **L_k (labelled control):** the protocol-7 fit on the identical games.

`fits/` holds each model list, its metadata and the fit log; `U*.low.json` is each sample's lowest-likelihood restart.

## Verdict

**Primary: pass (not strong).** The unlabelled history advantage averaged over U1–U4 (`learned_history − learned_population`, own scope, 128 draws) is **+0.012 [+0.001, +0.024]** per decision. The lower bound is above 0; the mean is below the +0.020 strong-pass level.

**Removing labels has a measurable cost (secondary):** labelled minus unlabelled learned history, averaged over the four samples, is **+0.010 [+0.001, +0.020]**. The labelled controls on the same games average +0.024 [+0.012, +0.035], about twice the unlabelled advantage.

**Against the privileged population prior, unlabelled history is not distinguishable:** +0.007 [−0.009, +0.025] (four-fit average).

**These blocks are less favourable to history than earlier ones.** Even history over the *true* family beats the population prior by only +0.015 [−0.005, +0.035] here (protocol 6: +0.044; protocol 7: +0.036). Unlabelled history reaches about half of that; family history vs unlabelled history is +0.008 [−0.008, +0.024].

Intervals are conditional on the fitted models.

## Results (own scope, 128 draws; gain per decision [95% CI])

| Fit | History advantage (learned history vs learned population) | Learned history vs population | Prediction gain (nats/action) | Posterior mass on actual policy | Seat-games matching true policy |
|---|---|---|---:|---:|---:|
| U1 | +0.025 [+0.003, +0.046] | +0.012 [−0.009, +0.033] | 0.055 | 0.778 | 0.887 |
| U2 | +0.006 [−0.014, +0.028] | +0.008 [−0.013, +0.028] | 0.053 | 0.778 | 0.888 |
| U3 | +0.017 [−0.003, +0.038] | +0.008 [−0.013, +0.028] | 0.051 | 0.770 | 0.858 |
| U4 | +0.001 [−0.020, +0.021] | +0.002 [−0.019, +0.024] | 0.054 | 0.784 | 0.884 |
| **U average (primary)** | **+0.012 [+0.001, +0.024]** | +0.007 [−0.009, +0.025] | | | |
| L1 | +0.022 [+0.002, +0.042] | +0.013 [−0.008, +0.034] | 0.058 | 0.784 | — |
| L2 | +0.017 [−0.002, +0.038] | +0.017 [−0.005, +0.039] | 0.058 | 0.785 | — |
| L3 | +0.023 [+0.003, +0.044] | +0.018 [−0.003, +0.039] | 0.056 | 0.778 | — |
| L4 | +0.032 [+0.010, +0.054] | +0.023 [+0.001, +0.043] | 0.059 | 0.789 | — |
| L average | +0.024 [+0.012, +0.035] | | | | |
| U1-low | +0.037 [+0.014, +0.060] | +0.018 [−0.003, +0.040] | 0.054 | 0.778 | 0.884 |

For reference on these blocks (from U1's run): family history vs population +0.015 [−0.005, +0.035]; oracle vs family history +0.012 [−0.003, +0.028]; population vs generic +0.075 [+0.050, +0.100]; true-family prediction gain 0.073 nats per action, posterior mass 0.803.

**Discovery works at the level of prediction.** The EM components line up with the true policies on 86–89% of seat-games. The unlabelled fits recover most of the labelled fits' prediction gain (0.051–0.055 vs 0.056–0.059 nats per action) and posterior mass (0.770–0.784 vs 0.778–0.789). The labelled fits are 0.02–0.05 nats per action short of the truth on the feasibility test games.

**Planning value is the weak link.** The small prediction gap becomes a +0.010 planning gap, and the four unlabelled fits differ widely (+0.001 to +0.025) despite near-identical prediction quality. That repeats protocol 7's pattern: planning value is noisier than prediction quality.

**Initialisation.** Each sample's 8 restarts end within 2e-4 nats per decision of each other in training likelihood, and agree with the selected restart on ≥ 0.967 of seat-games, so selection picks among nearly equivalent solutions. Yet U1-low (the worst S1 restart) has a history advantage of +0.037 against U1's +0.025; its learned history minus U1's is +0.007 [−0.009, +0.022]. Near-identical fits can differ by about ±0.01 in planning value, so no single fit's figure should be read on its own.

## Checks

- **Shared scoring:** 254,262 shared candidates compared across the nine runs, 0 mismatches.
- **Lineup identity:** held on 540 of 540 identical-opponent decisions in every run.
- **Validity:** all rows passed the protocol-7 validation.
- **EM likelihood:** no decrease between iterations in any of the 32 restarts (17–33 iterations each); component shares 0.31–0.37.

## Decision

The preregistered primary passes: history over policies discovered without labels still beats the matching population baseline. But it is smaller than with labels (a measurable cost of +0.010), it does not beat the privileged population prior, and on these blocks the true family itself has only a +0.015 edge. The honest summary: **unlabelled discovery recovers most of the predictive information but about half of the planning value of labelled fitting, in the friendliest synthetic setting.**

Possible next steps (not yet chosen):
- more unlabelled data (512 games) to test whether the labels' cost shrinks as it did for labelled fitting in protocol 7;
- leave the synthetic league: discovery from real opponent records (e.g. Pentobi levels or human games), where the family isn't from the fitter's own model class.

## Scope

A synthetic league of three stochastic softmax policies from the same feature-linear family as the fitter, with the true number of types (3) and equal mixing weights given to EM. Per-decision gains, not full-game strength; nothing here is measured against Pentobi.

Files:
- `readout.json`, the full read-out (`engine-rs/scripts/v6_unlabelled_readout.py`);
- `decision_values.jsonl.gz`: for every run and decision, the scoring value of each planner's pick, enough to recompute every comparison above;
- `runs/<fit>/manifest.json` and `summary.json` for all nine runs;
- `fits/`: the fitted families, their metadata (restarts, agreement, component mapping), fit logs and the lowest-likelihood restarts;
- `chain.sh` and `chain.log`.
