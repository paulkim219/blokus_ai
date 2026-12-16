# v6 protocol 7 (DRAFT, not preregistered): an observer that learns the family

Status: design options for review, written 2026-12-16 04:25 CT. Only a descriptive feasibility check has run (below). Nothing is preregistered, and no replay has run.

**Where protocol 6 left this line.** Bayesian history over the correct held-out family beats the population prior by +0.044 [+0.015, +0.075] per decision. That is about 72% of the oracle's advantage, and the remaining gap (+0.017) is not significant. Both `family_history` and `population` are privileged: they know the held-out policies exactly. Protocol 7 removes that privilege. Everything the planner knows about the opponents has to come from earlier games.

## Recommended design: learn the policies from G earlier games, labelled by seat

1. **Training games.** G league games on their own seed range. Each opponent seat is drawn from the three held-out policies, as in the replay. The hero plays the population planner's moves, or simply the base prior. Record the moves and which policy sat in each seat.
2. **Fit.** For each held-out policy, a multinomial logit over all legal moves, with the same 39 features and 6 bands as the prior. It is fitted by L-BFGS with an L2 penalty, as in `ml/n11_fit_prior.py`, on that policy's decisions only. The fitter already exists; it needs a small adapter, because the dumper reads `engines: "pentobi"` seats.
3. **New planners**, using the fitted models as league models 7–9:
   - `learned_population`: the population planner, but its continuations simulate the fitted models;
   - `learned_history`: `family_history` over the fitted models, also simulating them.
4. **Endpoints** (128 draws, own scope, fresh seed blocks):
   - **primary:** `learned_history_vs_learned_population`, the value of within-game history once the family must be learned;
   - **secondary:** `family_history_vs_learned_history`, the cost of learning;
   - **descriptive:** `learned_population_vs_generic`; each fitted model's held-out log-likelihood per action against the true policy's.
5. **G.** One primary value, fixed in advance. Based on the feasibility check below, I'd suggest **G = 128 games**, about 2,000 decisions per policy. G = 32, 64 and 256 would be reported descriptively, to show the learning curve.

## Feasibility check (descriptive, 2026-12-16 04:15 CT)

- **Data.** 1,000 league games (seeds 151,000,000–151,000,999; 800 training, 200 test). The hero plays the base prior. Each other seat plays one of the three held-out policies, drawn uniformly. Code: `engine-rs/examples/v6_league_games.rs` and `ml/v6_learned_family_feasibility.py`.
- **Fit.** Each policy was fitted with the n11 fitter on the first G training games.
- **Scoring.** On the test games: the fitted model's log-likelihood per action, minus the true policy's. And the per-action log-likelihood ratio between the policy that actually sat there and the mean of the other two. That ratio drives the seat posterior.
- **Consistency check.** The Python scoring of the true weights matches the Rust sampler's log-probabilities to 1e-14, so the features, bands and recent-move context agree exactly.

| G games | Decisions per policy | Fitted − true (nats per action) | Seat log-likelihood ratio, fitted (true 0.33 / 0.40 / 0.45) |
|---:|---:|---|---|
| 8 | 120–160 | −3.5 / −2.4 / −3.6 | 0.26 / 1.81 / −0.16 |
| 16 | 195–400 | −1.1 / −0.6 / −2.2 | 0.78 / 1.66 / −0.97 |
| 32 | 420–730 | −0.45 / −0.25 / −0.55 | 0.28 / 0.65 / 0.21 |
| 64 | 855–1,410 | −0.19 / −0.11 / −0.22 | 0.31 / 0.50 / 0.36 |
| 128 | 1,930–2,430 | −0.07 / −0.06 / −0.07 | 0.32 / 0.42 / 0.42 |
| 256 | 4,050–4,580 | −0.04 / −0.03 / −0.03 | 0.29 / 0.41 / 0.43 |
| 800 | 12,600–14,300 | −0.01 / −0.02 / −0.01 | 0.32 / 0.40 / 0.43 |

**Reading.**
- **Up to 32 games:** the fits overfit, and the seat evidence is erratic; for one policy it points the wrong way.
- **From 64 to 128 games:** the fitted policies separate the seats about as well as the true ones (ratios within about 0.05 nats), while their own-move prediction loses 0.06–0.2 nats. Labelled learning looks viable at about 128 games, but this is per-action prediction, not planning value, which only the replay can measure.
- **Caveat on the scale:** the policies here are the same feature-linear family as the fitter, the friendliest case for learning, so the curve is a lower bound on the data a real opponent would need.

**Why labelled first.** It isolates one question: how much data does a usable model of an opponent need? If labelled learning already loses most of the +0.044, unlabelled learning can't do better, and the line stops cheaply. If it keeps most of it, the next step is the unlabelled version.

## Alternatives

- **B. Unlabelled (EM).** The same games without seat labels, fitted as a 3-component mixture of logits by EM over whole seat-games. This is closer to real play, where nobody tells you who is who. But it adds label switching, local optima and an extra fitting procedure. Run it second.
- **C. Same opponent across games (memory).** Keep each opponent's posterior from one game to the next, so seat identity accumulates over games, not just within one. This is the realistic product case (the same human plays many games), but it is a different question: it isn't about learning the family. Worth a separate protocol after A.
- **D. Policy embedding.** Learn a low-dimensional per-opponent vector from many policies and infer it online. This is the most general option, but it needs a training population of many policies; three is too few. Not yet.

## Cost

- Code: the game generator and fit already exist (from the feasibility check); still needed are loading the fitted models into the league, two planners (in the `family_history` pattern), and Python contrasts and tests.
- Run time on the Mac: training games take minutes, the fit takes minutes per policy, and the replay of 512 blocks takes about 15 minutes with two more planners.

## Open questions for the user

1. Labelled first (A), or straight to unlabelled (B)?
2. Primary G = 128 (the feasibility knee)?
3. Should the hero's training-game moves come from the base prior (simple) or the population planner (matches the decisions)?
