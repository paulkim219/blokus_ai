# v6 replay protocol 5: lineup-aware control (Mac, 2026-12-15)

Preregistered in [docs/V6_OPPONENT_REPLAY.md](../../docs/V6_OPPONENT_REPLAY.md#lineup-aware-control-is-seat-identity-worth-anything-protocol-5-preregistered-2026-12-15) at `360ef225`, before any protocol-5 replay. Code at `bb2ee47c` (both run manifests record it). Mac CPU, six workers; the continuity run took about 1 minute and the fresh run about 5.

**Question.** Protocol 4 found the oracle (true policy per seat) above the correct population prior. Does that gain need to know *who sits where*, or only *which three policies are at the table*? The new `lineup` planner gets the actual three policies and assigns them to the opponent seats by balanced random permutations on its own random stream, sharing every playout draw with the other planners.

## Checks (all passed before reading any contrast)

- **Identity gate:** where all three opponents use one policy, `lineup` must equal `oracle` exactly. It did on 72 of 72 such decisions (continuity) and 212 of 212 (fresh). It differed from the oracle on 427 and 1,803 of the other decisions, so it is not a disguised copy.
- **Reproduction:** on the archived seeds 148,000,000–127, the six existing planners' planning margins at both budgets, their nominees and the held-out evaluation reproduce the archived protocol-4 records exactly, for all 3,224 archived candidates on 512 decisions.

## Deciding run: 512 fresh seed blocks (149,000,000–511), 2,048 decisions, 128 planning draws, `own` scope

| Comparison | Gain per decision [95% CI] | Changed decisions |
|---|---|---:|
| **Oracle vs lineup (primary)** | **+0.053 [+0.028, +0.081]** | 429 |
| Lineup vs population (secondary) | +0.004 [−0.025, +0.031] | 491 |
| Oracle vs population | +0.057 [+0.030, +0.085] | 534 |
| Population vs old generic | +0.072 [+0.034, +0.111] | 616 |
| Oracle vs old generic | +0.129 [+0.094, +0.166] | 658 |

**Decision (preregistered rule): primary lower bound > 0, so pursue per-player adaptation.** The secondary does not clear: knowing the table's composition without seats adds nothing measurable over the correct population prior. Essentially all of the oracle's advantage over the population prior comes from knowing which opponent is which (descriptive share for composition: 7%).

At 32 planning draws (descriptive): oracle vs lineup +0.034 [−0.002, +0.070], lineup vs population +0.028 [−0.017, +0.072], oracle vs population +0.062 [+0.021, +0.105].

## Continuity run: the archived 128 blocks (descriptive only)

At 128 draws: oracle vs lineup +0.037 [+0.001, +0.073], lineup vs population +0.063 [+0.012, +0.119], oracle vs population +0.100 [+0.045, +0.157]. On these seeds composition seemed to carry about 63% of the oracle's gain. The fresh run, four times larger and unseen, does not reproduce that.

## What changes from protocol 4's reading

- **Protocol 4's oracle gain was an upward draw.** On fresh seeds the oracle beats the population prior by +0.057, about half the archived +0.100.
- **"Only at high budget" does not replicate.** On the archived seeds, oracle vs population was −0.022 at 32 draws. On fresh seeds it is +0.062 [+0.021, +0.105] at 32, about the same as at 128.
- **The correct population prior matters as much as seat identity.** Population vs old generic is +0.072 on fresh seeds (it was +0.025 on the archived ones). Planning with the right *kind* of opponent model is worth roughly as much as knowing each opponent's identity.

## Scope

A synthetic league: three stochastic softmax policies, drawn independently per seat, with exact knowledge for the oracle. The gains are per scheduled decision (one midgame decision per game), not per game, and say nothing about strength against Pentobi or in full games. The current observer cannot extract seat identity from history (protocol 3: history vs generic −0.048; protocol 4: history vs population −0.073 [−0.140, −0.008]). The result justifies working on a per-seat observer; it does not show that one is achievable.

For a +0.05 primary difference at 80% power, the fresh run's block-mean SD (0.313) implies about 309 blocks; 512 were run.

## Files

- `continuity/`, `fresh/`: `manifest.json`, `summary.json`, and `blocks.jsonl.gz` (one line per seed block, sorted by seed; the raw runner records).
- `readout.json`: output of `engine-rs/scripts/v6_lineup_readout.py` (reproduction check, identity counts, decision, power).

Reproduce: `python3 engine-rs/scripts/v6_opponent_replay.py --transfer --lineup --workers 6`, then `--seed-base 149000000 --seeds 512 --out tmp/v6-replay-lineup/fresh`, then `python3 engine-rs/scripts/v6_lineup_readout.py research_paper/v6_opponent_replay_transfer_mac/population/blocks.jsonl.gz tmp/v6-replay-lineup/screen tmp/v6-replay-lineup/fresh` (run from `engine-rs/scripts`, adjusting paths). On the Mac, put `~/.rustup/toolchains/stable-aarch64-apple-darwin/bin` on `PATH` first; `~/.cargo/bin` has no shims.
