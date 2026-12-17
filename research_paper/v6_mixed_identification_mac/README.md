# v6 protocol 10, stage A: identifying L1, L4 and L7 at one table (Mac, 2026-12-16)

Preregistered in [docs/V6_OPPONENT_REPLAY.md](../../docs/V6_OPPONENT_REPLAY.md) at `5ae9b73b`, before any protocol-10 game. Code:
- games: `blokee-pentobi --mode pentobi-mixed` (`5ae9b73b`);
- analysis: `ml/v6_mixed_identification.py` (`41aec966`).

**Games.** One `v5.2` Blokee seat (budget 300), rotated through the four seats, against Pentobi 31.0 at levels 1, 4 and 7. Each Pentobi seat runs in its own process. The level order is drawn per game; the six orders occur 388–419 times each.
- Seeds 156,000,000–599 × 4 rotations: 2,400 games, 0 rule failures.
- Mean scores: L7 +1.3, v5.2 −9.5, L4 −14.1, L1 −24.5.

**Split.** 200 held-out seeds (800 games); models fitted on the other 400.

**Models and scoring.** Seat-aware level models (level × colour) and a seat-colour control, all n11 logits. Beliefs are formed after 3, 5, 8 and 12 decisions of every Pentobi seat.

## Verdict: pass

| Nats per decision [95% CI], averaged over checkpoints | Result | Rule |
|---|---|---|
| **Primary: history − population** | **+0.041 [+0.035, +0.048]** | lower bound > 0, mean ≥ +0.010 ✓ |
| Control: history − wrong history | +0.307 [+0.291, +0.322] | lower bound > 0 ✓ |
| Control: history − seat colour | +0.069 [+0.063, +0.076] | lower bound > 0 ✓ |
| Captured fraction at checkpoint 5 | **0.72 [0.67, 0.78]** | ≥ 0.5 ✓ |
| Oracle − population (reference) | +0.064 [+0.058, +0.071] | |
| Independent history − population | +0.033 [+0.028, +0.038] | |

**Individual opponents can be identified within a game, and early.** Under history, each seat's level is inferred from its own and the other seats' moves, using the constraint that each level appears once. History captures:
- 42% of the oracle's advantage after 3 moves;
- 72% after 5;
- 77% after 8;
- 93% after 12.

The one-of-each constraint is worth about a fifth of the gain: independent per-seat history reaches +0.033.

## By checkpoint

| Checkpoint (moves seen) | History − population | Oracle − population | Captured |
|---|---|---|---|
| 3 | +0.040 | +0.094 | 0.42 |
| 5 | +0.058 | +0.080 | 0.72 |
| 8 | +0.046 | +0.060 | 0.77 |
| 12 | +0.022 | +0.023 | 0.93 |

The oracle's advantage shrinks as the game goes on, because late moves are more forced. So the history advantage peaks around 5 moves seen, when identification is mostly done and many consequential moves remain.

## By level

| Level | History − population | Oracle − population | Oracle − seat colour |
|---|---|---|---|
| L1 | +0.073 | +0.103 | +0.179 |
| L4 | −0.041 | −0.025 | +0.010 |
| L7 | +0.087 | +0.111 | +0.105 |

**The gain comes from recognising the extremes.** L4 plays close to the table's average, so its own model predicts slightly *worse* than the three-model mixture. The mixture is better calibrated for a middle player, which is a modelling caveat. The value lies in recognising the weak and the strong player.

## What this does and does not show

- **Shown:** within-game identification of individual players. The table's strength is constant here, since every game holds one L1, one L4 and one L7, so this cannot be table-strength recognition. It also rules out seat-position recognition: the colour control is beaten by +0.069. The wrong-history control (+0.31) shows the inferred identity is seat-specific.
- **Not shown: planning value.** Protocol 8 showed that good prediction does not guarantee better decisions. By the preregistered rule, the next step is an alternative-move replay against real Pentobi processes.
- **Scope:** a constructed table (one each of L1, L4 and L7); Pentobi 31.0; n11 features; a single split.

Files:
- `readout.json`;
- `games.jsonl.gz` and `games.moves.jsonl.gz`, the 2,400 games with each seat's level;
- `games.sh`, `analyse.sh`, `chain.log` and `logs/`.
