# v5.6 pilot: search information over the network teacher in predicting Pentobi (Mac, 2026-12-16)

Preregistered in [../v56_teacher_search_preregistered.md](../v56_teacher_search_preregistered.md) at `fafbf6c8`, before the full extraction or any fit. Code `05d9cea7`:
- `Engine::root_prior`;
- `engine-rs/examples/v56_teacher_features.rs`;
- `ml/v56_teacher_prediction.py`.

**Data.** Pentobi 31.0 ladder, L5–L7, 173,939 decisions (`records.sha256`). Held out: 201 seeds, 58,301 decisions.

**Features**, for every decision:
- the `v5.5e-net` teacher head's prior over the legal moves (`rootBlend` 1.0, `teacher-config.json`);
- six search features from a `v5.5e-pro` search (`search-config.json`) at about 1,044 iterations (primary) and about 7,100 (descriptive).

Both run on the Mac's CPU with ONNX Runtime 1.31.1.

**Models.** Seat-aware logits per colour and band:
- **A:** n11;
- **T0:** teacher only;
- **T:** n11 + teacher;
- **TS:** T + search.

## Verdict: worth distilling (at the bar)

| Held-out nats per decision [95% CI] | about 1,044 iterations (primary) | about 7,100 iterations |
|---|---|---|
| **TS − T: search over the teacher (primary)** | **+0.104 [+0.100, +0.109]** | +0.157 [+0.152, +0.162] |
| T − A: teacher over n11 | +0.760 [+0.746, +0.773] | (same) |
| TS − A | +0.864 | +0.916 |
| Mean log-likelihood A / T0 / T / TS | −2.756 / −2.064 / −1.997 / −1.892 | TS −1.840 |

The primary's lower bound is above 0 and its mean is above +0.10, so by the preregistered rule it is **worth distilling**. The margin is small, though: the lower bound sits at the bar. The deeper search makes it clear (+0.157).

## Where the gain is

**The teacher dominates.** Adding it to the n11 features gains +0.76 nats per decision, more than twice what a deep v5.2 search added in stage A2 (+0.49). Its top move is Pentobi's 38.5% of the time; the short v5.5e-pro search's is 35.0% (35.7% deeper). The n11 features add only +0.067 to the teacher (T − T0).

**Search helps late, not early.** TS − T by own move:

| Own moves | about 1,044 iterations | about 7,100 iterations |
|---|---|---|
| 0–2 | +0.006 | +0.006 |
| 3–5 | +0.003 | +0.018 |
| 6–8 | +0.031 | +0.082 |
| 9–11 | +0.127 | +0.245 |
| 12–14 | **+0.286** | **+0.392** |
| 15–21 | +0.173 | +0.200 |

The teacher already captures the opening and early middlegame. What it misses is in the late middlegame and the endgame.

**The gain is similar at every level.** By level, at about 1,044 iterations: L5 +0.101, L6 +0.110, L7 +0.089. At about 7,100: +0.129, +0.171, +0.164.

## Implication for v5.6

- **The target should be the late game.** Distilling search-informed targets into the prior is justified mainly from about own move 9 on, where the teacher leaves +0.13 to +0.39 nats per decision on the table.
- **Late game is also where search is cheapest,** so it is open whether a distilled prior beats simply spending search there.
- **Strength is untested.** This measures prediction of Pentobi's moves, not playing strength. The teacher head *was* trained to imitate Pentobi (levels 7 and 8 pooled; [v5_hybrid_preregistered.md](../v5_hybrid_preregistered.md), network v3). Search adds late-game information even over a head trained on Pentobi's own moves.
- **Next step:** a distillation or late-game-prior pilot judged by games, not log-likelihood.

Files:
- `readout-b5.json` and `readout-b34.json`;
- `teacher-config.json` and `search-config.json`;
- `chain.sh`, `chain.log` and `logs/`.
