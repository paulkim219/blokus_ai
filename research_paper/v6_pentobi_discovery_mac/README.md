# v6 protocol 9, stage A: identifying real Pentobi opponents from their moves (Mac, 2026-12-16)

Preregistered in [docs/V6_OPPONENT_REPLAY.md](../../docs/V6_OPPONENT_REPLAY.md) at `d1bdcb86`, before any protocol-9 fit or evaluation; code `72819057` (`ml/v6_pentobi_discovery.py`).

**Records.** The existing Pentobi 31.0 ladder games at levels 5–7 (`records.sha256`): 2,400 games, 600 seeds × 4 rotations, 9,600 seat-games, 173,939 decisions.

**Split and fitting.** Held out: the 201 seeds with seed mod 3 = 2, all rotations and seats. Fitted on the other 399 seeds: pooled P, seat-colour S, labelled L5/L6/L7, and an unlabelled 3-component EM mixture (8 restarts, estimated weights). All models are 6-band n11 logits.

**Scoring.** Held-out seat-games are scored after 3, 5, 8 and 12 observed own moves, in nats per decision, averaged over the four checkpoints, with a bootstrap over the 201 test seeds.

## Verdict: fail

| Comparison | Gain (nats/decision) [95% CI] | Rule |
|---|---|---|
| **Primary:** unlabelled history − pooled | **+0.0007 [−0.0005, +0.0020]** | needs lower bound > 0 and mean ≥ +0.010 |
| Control: unlabelled history − wrong seat | +0.025 [+0.022, +0.027] | needs lower bound > 0 (passes, but see below) |
| **Control: unlabelled history − seat-position model** | **−0.0037 [−0.0054, −0.0020]** | needs lower bound > 0 (fails) |

Two of the three required conditions fail: the primary interval spans 0, and unlabelled history loses to the seat-position model. **Identification of real opponents is not shown.**

## What happened

**1. The levels barely differ through the n11 features.** Knowing each seat's true level (the labelled oracle) beats the pooled model by only **+0.006 [+0.004, +0.008]** nats per decision. In the synthetic league, the true family's prediction gain was about 0.07, more than ten times larger. With 2,100–4,800 training seat-games per level, this is not a data shortage: Pentobi levels 5–7 differ mainly in search strength, and that leaves little trace in a 39-feature move-prior logit. Even perfect identification of the level would add at most this much.

**2. EM found seat colours, not levels.** The components agree with the true levels on 38% of seat-games (test 39%), below the 50% of always guessing L6. Their level mix is close to the population's in all three. Instead, they split by seat:

| Component | Weight | Seat mix (blue / green / purple / yellow) |
|---|---:|---|
| 0 | 0.27 | 0.57 / 0.24 / 0.19 / 0.00 |
| 1 | 0.28 | 0.05 / 0.19 / 0.35 / 0.41 |
| 2 | 0.45 | 0.18 / 0.29 / 0.23 / 0.30 |

That is the confound the seat-position control was added for. Seat colour alone is worth +0.004 [+0.003, +0.006] over pooled, about as much as knowing the level. The wrong-seat control "passes" strongly (+0.025) for the wrong reason: another seat's history points to another seat's position component.

**3. History beats the mixture's own population, but not simpler baselines.** Unlabelled history beats the unlabelled population by +0.007 [+0.005, +0.009], but that population is itself worse than the pooled fit, at −0.006 [−0.007, −0.005]. Labelled history (inferring the level from moves) reaches +0.004 [+0.004, +0.005] over pooled, about two-thirds of the oracle's +0.006.

**By checkpoint** (descriptive). Gains shrink as the game goes on. The primary is +0.004 after 3 moves, +0.000 after 5, −0.000 after 8 and −0.001 after 12. The labelled oracle is +0.011 / +0.008 / +0.004 / +0.001. Late-game moves are forced enough that every model predicts them about equally.

**EM fit.** The restarts are stable:
- all 8 reached the same solution (final training log-likelihoods within 8e-5 per decision, agreement with the selected restart ≥ 0.9986);
- 24–41 iterations;
- two tiny likelihood drops (−2e-6 and −6e-6 per decision, in restarts 3 and 4), within the float32 tolerance, reported as the preregistration requires.

## Interpretation and next step

The preregistered fail branch names the 512-game synthetic diagnostic and richer opponent features. Two observations bear on that choice:
- **More Pentobi data is unlikely to explain the small level gain.** The labelled per-level models had thousands of seat-games each and still predict only slightly better than seat colour.
- **The representation is a more likely limit**, or the levels really do play alike as far as their next moves go. The opponent model sees moves only through the n11 features.

This does *not* settle how more synthetic training data affects unlabelled fitting. It only makes that question less important strategically, so the 512-game run is deferred.

**Exploratory follow-up (the user's diagnostic, after the run).**
- *The levels are distinguishable.* On held-out games where L5 or L7 faced three L6 opponents, the labelled models identify the lone seat's level with balanced accuracy 69.2% / 74.4% / 78.6% / 81.0% after 3 / 5 / 8 / 12 moves (chance 50%).
- *That knowledge barely predicts future moves beyond seat colour.* Against the seat-colour model, labelled history is −0.0001 [−0.0019, +0.0017] and the known true level +0.0015 [−0.0011, +0.0038].
- *So the difficulty is not detecting the differences.* It is that, in this representation, they say little about what the opponent will play next.

More useful next checks, each cheap and descriptive first:
- **A wider population.** Fit the labelled oracle across levels 1–7 from the same ladder (8,800 games). If even L1 and L7 are hard to tell apart through n11, the representation is the limit.
- **A search-aware feature.** For example, each candidate's rank or value under a short v5 search, because levels differ in search strength. Re-measure the labelled oracle at 5–7 with it. If the oracle gain stays near +0.006, identification against Pentobi 5–7 is not worth pursuing for Pro and Ultra.
- **A seat-aware opponent prior.** Seat colour is worth +0.004 nats per decision for free. That is small, and it is a prior change, not adaptation.

## Scope

Prediction only (stage A), per decision, on Pentobi 31.0 levels 5–7. Nothing about planning value or full-game strength. Human games, with far more stylistic variety, are untested.

Files:
- `readout.json`, the full read-out, including by-checkpoint results, components and restarts;
- `fits/fixed.npz` and `fits/em-r*.npz` (raw-scale weights, mixing weights, training responsibilities);
- `logs/`;
- `chain.sh`, `chain.log`, and the records' SHA-256 (`records.sha256`).
