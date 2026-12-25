# M12: v5.6 release games and the live level 9 test (preregistered)

**Written 25 December 2026, before any scored game.** Paul approved the level 9 test and said to start now, before Argon's release. Plan: `docs/roadmap-2026-12/ROADMAP.md` on the main checkout.

## Players
| Name | What |
|---|---|
| `v55e` | `v5.5e-pro` as played: its own first choice on turns 1 to 3 |
| `v56` | `v5.6-pro`: `openingRankTable` [[1,3,1,2],[3,3,2,3]] (blue, green, purple, yellow) and `interiorCap.lazy` |
| `v56L9` | `v56`, but Pentobi 31.0 level 9 chooses its own turns 4 to 8 (`--proxy-level 9 --proxy-turns 4-8`) |

All: `--opening-random-plies 0`, budget 300, network on the processor with one thread, three Pentobi rivals in their own processes, book on, four rotations a seed. On borrowed turns Pro's own search still runs, so the random streams match `v56` and its own choice is logged.

## Checks already done
- Engine tests: 39 of 39. `v5.5e-pro` replays stored M7c games 4 of 4 with the new program.
- Compact against ordinary layout, both in one process: 240 of 240 Blokee positions identical (ranking, visits, value bits, iterations, network calls). Peak process memory 1,287 to 601 MiB (largest of ten processes each).
- **Found on the way:** ONNX Runtime's last digits on the Mac differ between processes when many run at once (logits by up to 0.007, same top move 24 of 24). A first comparison in separate processes matched only 120 of 240 for this reason; the ordinary layout differs from itself in the same way. So each chain runs one match program at a time.

## Games
| Machine, order | Test | Seeds |
|---|---|---|
| Mac 1 | Idle timing: ordinary and compact, three alternating runs each, 50 positions | – |
| Mac 2 | `v56` at L7 | 121,020,000 to 079 |
| Mac 3 | `v56L9` at L7, 10 games at once | the same 80 |
| Mac 4 | `v55e` and `v56` at L8 | 121,010,000 to 026 (27) |
| PC 1 | L7 labels at stored early splits (below) | – |
| PC 2 | `v55e` and `v56` at L7, blocks of 25, order alternating | 121,000,000 to 099 |
| PC 3 | `v55e` and `v56` at L8 | 121,010,027 to 034 (8) |

**Change from the roadmap:** the PC's own logs give 80 L7 and 17 L8 seeds an hour a player, so most L8 seeds move to the Mac. Totals stay 100 and 35. Pilot seeds 120,900,000 on are used up and not scored.

## Reading, fixed now
Points: player's score minus the mean of the other three. Paired by seed; 95% range from resampling whole seeds (10,000). Nothing is read before its block is complete. No extension without Paul's word.

1. **v5.6 ships** if all hold: L7 difference (100 seeds) above 0; L8 difference (35 seeds) not below −2.0; first places at L7 not down more than 3 percentage points (ties shared). If L8 is unfinished the opening waits.
2. **Compact memory** ships if its idle mean time is at most 5% above the ordinary layout's and its peak memory is lower. Otherwise v5.6 uses the ordinary layout; the moves are the same, so the games stand.
3. **Live level 9 test,** `v56L9` minus `v56`, 80 seeds: **+1.0 or more: go on. 0 or less: this v6 stops. Between: undecided,** about 170 more seeds needed. Expected error about 0.8. Fewer than 60 complete seeds: no reading.
4. **L7 labels.** Positions: the first splits on turns 4 to 8 between control and GL, 2X, HALF or adaptive (seeds 108,600,000 to 249, those with an L9 label), and between control and adaptive in M11g (seeds 108,600,800 to 1,999). Edge per disagreement, undecided pairs counting zero, each arm's mean removed. On the first set L9 has +0.95. **+0.5 or more: repair Pro's search first. +0.2 or less: L9's extra time matters. Between: do the study first.** Seeds 2,000 to 3,199 stay unlabelled.

Also shown, not deciding: colours, how often L9 changes Pro's move and to what (runner-up or a third move).
