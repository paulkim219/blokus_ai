# M13: first v6 games, opening search and first training — rules fixed before the games

25 December 2026. Approved by Paul ("Yes, let's do that"), until 08:00 CT on 26 December. Source: `docs/roadmap-2026-12/round6/DECISION.md`, signed by both researchers. Points: the player's score minus the mean of the other three. A seed is four games, one per colour. 95% ranges resample whole seeds.

## 1. Four players at L6 (Mac), 400 paired seeds, 130,000,000 to 399
They differ only on own turns 4 to 8 (`native.net.early`). All use v5.6's opening and today's network.

| | Turns 4 to 8 |
|---|---|
| A | v5.6 |
| B | `glance`: the network's first choice, no search |
| C | `look`: its 16 best moves are played on the board and read once. The first choice and the best 5 others (margin + preference) get 3 sampled rounds of the rivals' replies, with the same luck for every candidate, and are read again |
| D | `advise`: v5.6's search, then the same second look at its 5 most visited moves |

Score in C and D = (margin after the move + mean margin a round later) / 2 + 1 × preference. The preference is the network's log-probability (C) or the log of the visits over the top move's visits (D).

**Reading, once, when all 1,600 seeds are played:**
- **Shape:** C at A − 1.5 or better: v6 leads alone. Below: v6 advises Pro, as in D.
- **C beats B by +0.5 or more:** C's choices also teach the second training.
- **Red flag:** C not above B, D not above A, and B and C both below A.
- **D at +0.3 or more over A:** D may join v5.7.
- Mean thinking time is shown beside the points, measured on idle stored positions: ten games at once slow the network's reads unevenly, so times from the games do not compare players. If L6 runs below 300 seeds an hour a player, each gets 250 seeds (the first 250).

## 2. Opening search (PC), 131,000,000 on
v5.5e-turbo against L6, 40 lines a colour: v5.6's line, about half the rest with its first two moves and a new third move, the others with new first moves. Three stages by colour: all lines, then the best 12, then the best 4; v5.6's line stays in every stage. About 22,000 games, 40/30/30%. All lines of a stage share seeds. Hard stop 00:45.
**Lines** (`engine-rs/scripts/m13_lines.py`): five-square pieces only; new thirds and new starts by today's network, and Pentobi's best own starts in stored games. **Ranking:** paired difference to v5.6's line over all stages so far. **Switch rule:** a colour changes its line only if the best line's difference, shrunk with a prior of −1.0 ± 1.5 points (new lines are expected to be worse) and its own paired error, is above zero. **If no colour changes, there is no opening test.**

**The changed opening in Pro (Mac):** 200 paired seeds at L7 (132,000,000 on), 35 at L8 (132,010,000 on). It goes on if L7 is above 0 and L8 not below −2. If L7 is within 0.6 of zero: 200 more seeds, once.

## 3. First training (PC graphics card)
Stored Blokee games, today's weights as the start. One output learns the network's own readings of the real board later (up to our turn 10, nearer rounds count more), a separate one the final score. The policy is held to today's. Kept out: L9's choices, all seeds of the stored test pairs, M11g seeds 2,000 to 3,199, and every M12 and M13 seed. Held-out pairs set how much each output counts, before any game.

**Reading:** version C with the new network on the seeds of part 1 against C with today's. Red flag and less than +0.3: v6 ends. Otherwise the second training follows. Error about 0.4, so this is a first sign only.

## 4. Root network weight 1.0 in Pro (Mac, fills gaps, dropped first)
A with `rootBlend` 1.0 against A at L6, 800 paired seeds (130,000,000 to 799). +0.3 or more: it may join v5.7.

## Checks before any scored game
- Early turns off: 16 of 16 stored v5.6 games (L7, seeds 121,020,000 to 003) repeat move for move.
- `glance` equals the Python reference on 120 of 120 stored positions. `look` with greedy replies gives the same top move on 119 of 120 and the same full order on 114; every gap is rounding (0.05 points or less) in the network runtime.
- Reading boards one at a time instead of in batches changes no choice (40 of 40) and takes 237 ms a move instead of 814 on an idle Mac. With ten games running both take about the same total time; 19 of 20 whole unscored games are identical.
- Unscored L6 games (seeds 139,000,000 to 004) with all four players: no failure.

## Addendum, 25 December, 19:48 (no game score read; the larger network has no result yet)
- **First training `v6a`** (same size as today's network, 30,000 steps, 78 min): held-out explained variance 0.766 to 0.810 for the board later, 0.347 to 0.442 for the final score. On all 6,922 stored pairs: right after the move +0.38 (today) to about +1.1; with the engine's whole second look +0.70 [+0.35, +1.03] to +1.11 [+0.77, +1.45], correlation 0.078 to 0.118. Every mix of the two outputs from 0.5 to 1.0 gives the same correlation; **fixed at 0.75 later, 0.25 final.**
- **A larger network `v6b`** (128 wide, 10 blocks instead of 96 and 8) trains on the same games while the card is free. **Choice, fixed now:** it plays the 400 seeds instead of `v6a` only if its correlation in the whole second look, same mix, is at least 0.010 higher (0.128 or more) and a move on the idle Mac stays under Pro's time. Only one of them plays. All other rules stay.

**21:05, choice made by the rule above:** `v6b` plays. Whole second look, mix 0.75, 6,922 pairs: correlation 0.1283 against 0.1181 for `v6a` (+0.0102, range −0.005 to +0.026, so a narrow pass) and 0.0780 for today's network; points +1.19 [+0.84, +1.55], +1.11 and +0.70. A move takes 0.32 s beside running games (`v6a` 0.21 s). Exported files equal the trained weights on 64 boards (margins within 0.02 points, same first move 64 of 64). Player name in the games: `Cb`.

**22:25, the night runs by itself** (`engine-rs/scripts/m13_night.sh`, no score read): idle thinking times, `Cb` on the seeds of part 1, the new opening (`O`) if any colour switches, 200 more L7 seeds once if the difference is within 0.6 of zero, then the root weight in the time left (dropped first). A colour that does not switch plays exactly as v5.6.

# Night plan until 10:00 CT, 26 December (approved by Paul; written 23:01, before any score below was read)

Paul: replace the root-weight test by Pro plus the trained second look, and plan experiments until 10:00 for both v5.7 and v6. The first plan's part 4 is dropped. All choices follow rules in code (`m13_pick.py`, `m13_opening_config.py`); the machines go on without help (`m13_night2.sh` on the Mac, `m13_pc_night.sh` on the PC).

**New facts used.** The second look's reading a round later is noisy with 3 lines: correlation with the 6,922 pairs 0.101 with one draw of replies, 0.070 with another. With 12 lines it is 0.111 and the whole look 0.132. Two rounds ahead do not help (0.123 with 8 lines). 12 lines stay below Pro's time on an idle Mac.

| Player | Turns 4 to 8 | Games |
|---|---|---|
| `Cb` | v6, first trained network, 3 lines | Mac, L6, 400 seeds (running) |
| `Cx` | v6, first trained network, **12 lines** | PC, L6, the same 400 seeds |
| `Ce` | as `Cx`, but the network leads **turns 4 to 10** | PC, L6, the same 400 |
| `Cc` | as `Cx`, network after the **second training** | PC, L6, the same 400 |
| `P` | whichever of the four has the most points at L6 | PC, L7, 132,000,000 to 199; Mac, L8, 132,010,000 to 034 |
| `O` | v5.6 with the new opening, if a colour switches | Mac, L7 200 seeds, L8 35, against `A` |
| `Db` | Pro, then a second look by the first trained network (3 lines, top five) | Mac, L6, the 400 seeds |
| `OD` | the new opening if above zero at L7, plus the second look (`D` or `Db`) with more points at L6 | Mac, L7 and L8 on `O`'s seeds |

**Second training (`v6c`, PC).** Goes on from `v6b`. Stored games as before; branched games (six moves from one real position, turbo and L6 replies, about a fifth L7) teach the *differences* between moves; the second look's own choices (6 lines) on stored positions of turns 4 to 8 teach the move list, because C beat B by more than 0.5. Branched games stop at 03:30, training at 06:05.

**How to read the morning.** L6 differences carry an error of about 0.4, L7 with 200 seeds about 0.6, L8 with 35 about 1.3. Games of the two machines may be compared: every move is a fixed amount of work. `P` and `OD` were chosen on L6 games, so their L6 points flatter them; only L7 and L8 count for them. These are signs, not release tests: v6's test on fresh seeds and v5.7's 400 L7 and 50 L8 seeds are still to come. If the opening is within 0.6 of zero at L7, its 200 extra seeds follow in the day.

**03:40, order changed for time (no score of `Cx` read):** a v6 player with 12 lines takes about 2 h 15 min for 400 L6 seeds on the PC. `Cc` therefore plays right after `Cx`, and `Ce` (lead to turn 10) is dropped tonight. `P` is chosen among `Cb`, `Cx` and `Cc`. Only 1,092 of the 32,478 branched games (3%, not a fifth) used L7 replies: they were far slower than planned.

**03:45, Mac order for the last hours (no L7 or L8 score read):** L8 takes about 65 minutes a player, so only one more L8 test fits. It goes to `P` (v6), because the new opening has its own L8 games. `OD` plays L7 only, 150 to 200 seeds.

**05:08, second training corrected on held-out data, before any `Cc` game.** `v6c` (as planned) lost judging skill: held-out explained variance 0.8095 to 0.783 for the board later and 0.450 to 0.429 for the final score at its saved step, held-out branched pairs 0.333 to 0.300 and falling with more steps, so 4,869 branched positions were memorised rather than learned. On the 6,922 pairs, 12 lines: right after the move 0.090 (`v6b` 0.123), a round later 0.118 (0.111), both 0.123 (0.132), +1.37 points against +1.30. Its move list did improve (agreement with the second look 63% to 72%). **`Cc` therefore plays `v6d`:** the same start and list labels, no branched games, judge outputs held to `v6b`'s, normalisation frozen. Its pair exam is reported but does not decide.

### Addendum, 26 December, 08:05 (no L7 or L8 score of `P` or `OD` seen)

The PC plays L7 at about 50 minutes for 50 seeds, not 25 to 30, so it will finish only two blocks of `P` (seeds 132,000,000–099), or three if the second ends before 09:25. The Mac plays one more block of `P`, seeds 132,000,150–199, when its own schedule is done (start before 09:37). Strength does not depend on the machine (fixed work per move). `P` minus `A` at L7 is read once, on all complete blocks, at the end; `A` has all 200 seeds.
