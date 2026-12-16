# v6 protocol 9, secondary diagnostic: known Pentobi level (1–7) vs seat colour (Mac, 2026-12-16)

Descriptive, preregistered as the secondary diagnostic in [docs/V6_OPPONENT_REPLAY.md](../../docs/V6_OPPONENT_REPLAY.md) (`c9c6bdab`). Code `d4d748eb` (`ml/v6_level_oracle.py`).

**Data and split.** All 12 Pentobi 31.0 ladder files, L1–L7: 8,800 games, 621,195 decisions (`records.sha256`). Held out: seeds with seed mod 3 = 2. That gives 734 test seeds and 207,276 test decisions.

**Models.** Seat-aware n11 logits, one per seat colour and band:
- **S**, fitted on all levels;
- **O_l**, fitted on level l only.

Each held-out decision is scored by S and by its true level's O. Results are the gain O − S in nats per decision, bootstrapped over held-out seeds.

## Result

Overall: **+0.082 [+0.077, +0.088]**.

| Level | O − S, all moves | O − S, own moves ≥ 3 | Test seeds |
|---|---|---|---:|
| L1 | +0.210 [+0.199, +0.221] | +0.224 | 133 |
| L2 | +0.101 [+0.095, +0.107] | +0.117 | 267 |
| L3 | +0.031 [+0.027, +0.035] | +0.037 | 267 |
| L4 | +0.003 [+0.000, +0.006] | −0.001 | 266 |
| L5 | +0.027 [+0.022, +0.031] | +0.030 | 267 |
| L6 | +0.148 [+0.139, +0.157] | +0.165 | 201 |
| L7 | +0.259 [+0.237, +0.280] | +0.261 | 67 |

By own move: 0–2 +0.045, 3–5 +0.142, 6–8 +0.131, 9–11 +0.101, 12–14 +0.062, 15–21 +0.004.

## Reading

**The n11 representation does see playing strength.** When the population spans L1 to L7, knowing the level is worth +0.08 nats per decision on average, more than ten times stage A's within-L5–L7 figure. The gain is U-shaped around L4, the centre of this population: weak (L1–L2) and strong (L6–L7) levels play very differently from the pooled average.

**Stage A's failure is specific to a narrow, strong population.**
- Within L5–L7, the known level was worth only +0.0015 over seat colour (stage A follow-up), and +0.006 once search is known (stage A2).
- Adjacent strong levels play alike move by move, while weak and strong levels do not.

What decides whether opponent identification pays is the **spread of the opponent population**, not the representation alone.

**Implication for v6.** This supports the redirect towards diverse opponents. A population that mixes skill levels, such as human players across the app's range, is where identifying the opponent has real predictive value. Whether that value changes the best move (stage B) is still untested.

**Caveats.**
- **Most level variation is between games, not within them (the user's check).** Every ladder game pairs two adjacent levels, one seat against three. On the held-out games, 93.3% of the variance in level number is between games and only 6.7% within. That is a property of the ladder design, not a decomposition of the gain. But it means a model that recognises the general strength of the *table* could capture much of this +0.08 without telling individual players apart. Within-game identification is untested; protocol 10 (L1, L4 and L7 at one table) is designed for it.
- O − S here measures distance from this population's mix, so the figures depend on which levels are in it.
- The per-level models have less data than S, most of all L7 (67 test seeds, about 1,070 training seat-games), which biases O − S *down*.
- Prediction only, single split.

Files:
- `readout.json`;
- `l17.sh`, `l17.log` and `l17-fit.log`;
- `records.sha256`.
