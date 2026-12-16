# v6 protocol 9, stage A2: search-aware prediction of Pentobi levels 5–7 (Mac, 2026-12-16)

Preregistered in [docs/V6_OPPONENT_REPLAY.md](../../docs/V6_OPPONENT_REPLAY.md) at `c9c6bdab`, before any search feature was computed; code `6ef51979` (`engine-rs/examples/v6_search_features.rs`, `ml/v6_search_prediction.py`).

**Data.** Stage A's records and split (Pentobi 31.0 L5–L7 ladder, 173,939 decisions; 201 held-out seeds, 58,301 held-out decisions).

**Search features.** For every decision, a v5.2 base-config search from the Pentobi seat's position, in two runs:
- **primary:** 300 base iterations (about 1,064);
- **descriptive repeat:** 2,000 base iterations (about 7,090).

Each candidate gets six features (listed, visited, ln(1 + visits), visit share of the maximum, value gap to the best visited move, top). The search rows are checked against the n11 dump decision by decision.

**Models.** Seat-aware logits, one per seat colour and band:
- **A:** n11 features;
- **B:** A + search features;
- **C:** B + search × level (known level, L6 the base).

## Verdict: small. Opponent identification against Pentobi 5–7 is closed

| Held-out nats per decision [95% CI] | 300 base iterations (primary) | 2,000 base iterations |
|---|---|---|
| **C − B: known level, given search (primary)** | **+0.0061 [+0.0049, +0.0074]** | +0.0056 [+0.0044, +0.0066] |
| B − A: search features (secondary, v5) | **+0.322 [+0.315, +0.329]** | +0.488 [+0.479, +0.497] |
| Mean log-likelihood A / B / C | −2.756 / −2.434 / −2.428 | −2.756 / −2.268 / −2.263 |

The primary's lower bound is above 0 but its mean is below +0.010, so the result is **small**. Under the preregistered rule, opponent identification against Pentobi 5–7 is closed. v6 is redirected towards behaviour differences that change the best move, with more diverse opponents, including humans.

## What the level adds, and where

| C − B (300 base iterations) | Value |
|---|---|
| L5 seats | +0.011 [+0.008, +0.013] |
| L6 seats | +0.000 (the base level, ≈ 0 by construction) |
| L7 seats | +0.013 [+0.008, +0.018] |
| Own moves 0–2 | **+0.026 [+0.020, +0.031]** |
| Own moves 3–5 | +0.004 |
| Own moves 6–14 | +0.002 to +0.003 |
| Own moves 15–21 | −0.000 |

- **The level's information is mostly in the opening.** There, v5 plays heuristic openings and Pentobi plays from its book, so this is likely book differences between levels.
- **In the middlegame,** knowing the level adds only 0.001–0.004 nats per decision once the search is known. With the deeper search it adds 0.001.
- **Stronger levels do not follow the short search more closely.** The search's top move is Pentobi's move on searched decisions:

| Base iterations | L5 | L6 | L7 |
|---|---|---|---|
| 300 | 37.3% | 37.9% | 36.1% |
| 2,000 | 38.0% | 41.3% | 40.2% |

## For v5: search predicts Pentobi far better than the prior features

Adding the short search's view of each candidate improves held-out prediction of Pentobi's moves by +0.32 nats per decision, and +0.49 with the deeper search. The gain is largest in the middlegame. By own move:

| Own moves | 300 base iterations | 2,000 base iterations |
|---|---|---|
| 0–2 | +0.01 | +0.01 |
| 3–5 | +0.07 | +0.22 |
| 6–8 | +0.25 | +0.55 |
| 9–11 | +0.58 | +0.91 |
| 12–14 | +0.72 | +0.90 |
| 15–21 | +0.31 | +0.34 |

The gain is similar for all three levels. This is expected in part: Pentobi plays by search, so search predicts it.

It means v5's n11 opponent prior leaves most of the predictable structure of Pentobi's moves unused. That matters wherever v5 models opponents cheaply, for example its interior-node priors or rollout policy. Whether a search-informed opponent model is affordable inside the tree, and whether it helps strength, is untested. Treat this as a prediction result, not a strength result.

## Scope

Prediction only, per decision, Pentobi 31.0 levels 5–7, a single split. Search features come from v5's own engine, so "follows the search" partly measures agreement between two search engines. Below own move 3 the features describe v5's heuristic opening, not a search.

Files:
- `readout-b300.json` and `readout-b2000.json`;
- `a2-extract.sh`, `a2-fit.sh` and `a2.log`;
- `logs/`.
