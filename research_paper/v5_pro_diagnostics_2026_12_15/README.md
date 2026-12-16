# Pro’s first searched move

Across 256 identical fourth-turn positions, v5.5e Pro removed **8.62%** of the next player’s legal placements and Pentobi 31.0 L7 removed **10.10%**. The paired difference was −1.48 percentage points [−2.37, −0.60]. These checks measure blocking and mobility. The effect on winning or final margin is unknown.

## Distinguish the board from the choice

The three Mac control logs have 900 independent seeds, four seat rotations each, against three L7 opponents. Pro uses its heuristic for its first three moves. The harness samples among top choices during the first eight plies. The opening book belongs to Pentobi. Own turn four is Pro’s first scheduled search. Replacing Pro’s first three moves with neural choices previously cost 2.71 points in P-OPEN.

In 43,200 eligible recorded placements on turns 4–7, I enumerated every legal move and counted how many legal replies it would remove. The maximum for each board measures its blocking opportunities. Each color is compared against the two rotations where that color and its successor both play L7. No comparison between such rotations fixes the board.

| Own turn, all seats | Pro removed | L7 removed | Difference in percentage points | Difference in maximum attainable |
| --- | ---: | ---: | ---: | ---: |
| 4 | 8.86% | 11.36% | −2.50 | −2.04 |
| 5 | 8.40% | 9.94% | −1.54 | −0.97 |
| 6 | 7.35% | 8.81% | −1.46 | −0.02 |
| 7 | 6.82% | 7.94% | −1.12 | +1.07 |

The average difference was −1.66 percentage points over turns 4–7 and +0.01 over turns 8–15. On blue’s fourth turn the observed gap was −7.50 points. Even the maximum available block differed by −7.91 points (17.66% versus 25.57%). The opening positions differ substantially. This rules out reading the raw −7.50 as a direct measure of search error. The maximum ignores strategic merit. It is a diagnostic and should never be the engine objective.

## Same-position check

I sampled 64 Pro prefixes per seat from distinct control seeds and replayed each into a fresh one-thread Pentobi L7 process with book enabled. I compared its proposed move with Pro’s recorded move. Every move was legal. The prefix, player, pieces, opponent options and board were identical within each pair. Pentobi started fresh, with no inherited search tree. No new games were played to completion.

| Mover | Pro removed | L7 removed | Pro minus L7, pp [95%] | Difference in own remaining placements |
| --- | ---: | ---: | ---: | ---: |
| Blue | 6.58% | 8.04% | −1.47 [−2.92, −0.03] | −5.88 |
| Green | 4.77% | 8.47% | −3.70 [−5.99, −1.58] | +15.83 |
| Purple | 12.08% | 12.78% | −0.70 [−2.77, +1.28] | +0.27 |
| Yellow | 11.05% | 11.10% | −0.05 [−1.32, +1.22] | −7.22 |
| All | 8.62% | 10.10% | −1.48 [−2.37, −0.60] | +0.75 |

Intervals resample complete pairs within seat, 10,000 draws. The color breakdown is exploratory. The largest same-board difference occurs in green, where Pro also kept more legal options. Counts of placements do not measure the quality of those options. Fresh games must decide whether extra blocking helps Pro.

## One proposed screen

Freeze moves 1–3 and all later search behavior. On own move four only, consider the four most visited moves. Among same-size alternatives that preserve at least the leader’s own legal count, test a single small root-only pressure adjustment. Log how often the choice changes on development boards and verify the zero setting reproduces the control. Avoid a seat-specific rule fitted to these results. Freeze one variant before matches.

Use a paired screen with 300 fresh seeds, four rotations each, against three Pentobi L7 instances. Compare to v5.5e Pro at budget 300 and equal time on the same hardware. Include the fourth-turn cost in whole-game time. Advance only if the lower 95% seed-block bound for improvement in Pro’s margin against the opponents’ mean clears zero, with no clear first-place loss. Track each opponent’s score. Confirm separately on fresh seeds. Keep multithreaded search on a separate matched-resource benchmark. No L7 screen has been launched.

## Why to drop the current win rule

The 64-position pilot tested the two leaders using 12 paired v5.3 Nano continuations per candidate for all four seats. The win rule switched 13 moves and scored −0.16 [−0.58, +0.18] relative to the visit leader. Always playing the runner-up scored −0.23 [−0.89, +0.44]. That average cannot bound the gain of a selector that changes its mind by board. Favorable and unfavorable alternatives can cancel.

As an extra exploratory check, for each root I tried all 924 six-versus-six splits, choosing the runner-up only when it won on mean margin in the first half and scoring it in the other half. The estimated gain was −0.13 [−0.53, +0.31] across the same 64 independent positions. The splits are dependent and were averaged before resampling positions. The earlier planning estimate of 238 close positions applies only to detecting a half-point difference for the two unconditional alternatives at the observed Nano variance. R1 and H3a tested other mechanisms. None motivates more work on this rule now.

## Files and reproduction

- [screen.json](screen.json) gives the original diagnostics and hashes. [phases.json](phases.json), [opportunity.json](opportunity.json), [same_board.json](same_board.json) and [split_replay.json](split_replay.json) report the additional checks.
- Run `python3 -B diagnose.py` and `python3 -B same_board.py` here with NumPy to recalculate the summaries from the archived data. The first script expects the compressed CSV. The second validates the recorded Pro move effects against that file.
- [opportunity.rs](opportunity.rs) and [same_board.rs](same_board.rs) are standalone Rust example sources for the hybrid engine at fb231e74. Both read the decompressed [control logs](control-moves.jsonl.gz) as their first argument and write CSV to standard output. The latter expects the standard Pentobi executable and book under the user’s src directory. Its parallel workers handle independent positions. The original run used the Mac hybrid build.
- [Original scratch sources](original-probes.tar.gz) preserves the original exploratory Python, Rust and shell files, the sampled Pro inputs and several derived arrays. These are source snapshots with original machine paths and optional ML dependencies. The JSON and CSV analyses above can run directly from the archive without the scratch directory.
- [Mixed benchmark design](mixed/design.json) and [proposed rotations](mixed/schedule.jsonl.gz) describe 300 screen and 800 confirmation blocks. These files contain a design and a schedule only. The four-arm full-game runner remains future work.
