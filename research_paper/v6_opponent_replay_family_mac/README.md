# v6 replay protocol 6: Bayesian history over the correct family (Mac, 2026-12-16)

Preregistered in [docs/V6_OPPONENT_REPLAY.md](../../docs/V6_OPPONENT_REPLAY.md) at `1070ecc1`, before any protocol-6 replay; code `a576b37b` (recorded in the manifest). 512 fresh seed blocks, 150,000,000–150,000,511 (2,048 decisions), Mac CPU, four workers, about 13 minutes.

**Question.** Protocol 5 showed that knowing who sits where is worth about +0.05 per decision over the correct population prior. The frozen observer cannot recover it, but it models the wrong family. With the right family, can the public history before a midgame decision identify the seats?

**New planner, `family_history`:** the frozen observer's Bayesian update, over the three held-out policies instead of the original styles. It is privileged (it knows the family), so it is an upper bound for an observer that must learn the family.

## Result (128 planning draws, `own` scope)

| Comparison | Gain per decision [95% CI] | Changed |
|---|---|---:|
| **Family history vs population (primary)** | **+0.044 [+0.015, +0.075]** | 499 |
| Oracle vs family history (secondary) | +0.017 [−0.005, +0.038] | 306 |
| Oracle vs population | +0.061 [+0.032, +0.094] | 531 |
| Oracle vs lineup-aware | +0.035 [+0.009, +0.061] | 417 |
| Lineup-aware vs population | +0.026 [−0.003, +0.057] | 492 |
| Population vs old generic | +0.100 [+0.062, +0.136] | 640 |
| Frozen observer (old family) vs population | −0.147 [−0.190, −0.107] | 649 |

Prediction: the family posterior gains **+0.075 nats per observed opponent action** over the uniform family predictor (48,857 actions after the warm-up). The frozen observer loses −0.122 over its own uniform predictor on the same decisions.

**Decision (preregistered rule): primary lower bound > 0.** A game's history can identify the seats when the family is right. History over the correct family recovers about 72% of the oracle's advantage over the population prior, and the remaining gap is not significant. Next: an observer that has to learn the family (from earlier games or a policy embedding), scored against this planner.

At 32 draws (descriptive): family history vs population +0.029 [−0.015, +0.072]; oracle vs family history +0.023 [−0.008, +0.055].

**Replication of protocol 5 on an independent range:** oracle vs lineup-aware +0.035 [+0.009, +0.061] (protocol 5: +0.053); the lineup/oracle identity held on 228 of 228 identical-opponent decisions.

## Scope

A synthetic league of three stochastic softmax policies with known likelihoods; the observer uses exactly the likelihood the opponents sample from, the most favourable case for inference. Per-decision gains, not full-game strength; nothing here is measured against Pentobi.

Files: `manifest.json`, `summary.json`, `blocks.jsonl.gz` (one line per seed block, sorted by seed).
