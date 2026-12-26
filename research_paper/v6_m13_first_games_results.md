# M13 results (rules: `v6_m13_first_games_preregistered.md`)

## 1. Four players at L6, 400 paired seeds each (6,400 games, read once, 25 December, 22:42)

| Player, turns 4 to 8 | Points | Minus Pro (A) | First places | Thinking time a move, idle Mac |
|---|---|---|---|---|
| A: v5.6-pro | +7.06 | | 35.3% | 1.60 s |
| B: network's first choice | +4.52 | −2.54 [−3.35, −1.73] | 31.7% | 0.004 s |
| C: network with a second look | +7.19 | +0.13 [−0.69, +0.92] | 36.5% | 0.25 s |
| D: Pro, then a second look at its top five | +7.70 | +0.65 [−0.02, +1.31] | 38.6% | 1.77 s |

C minus B +2.67 [+1.91, +3.43]. D minus C +0.52 [−0.23, +1.29]. D's first places +3.29 pp [+0.88, +5.75].

**By the fixed rules:** v6 leads turns 4 to 8 alone. C's choices also teach the second training. No red flag. D may join v5.7.

**Fairness check after the read:** in the games C's turns 9 and later took 2 to 3 times as long as A's. On 18 stored positions from C's games (turns 9, 11, 14) both do the same search: same iterations, network calls, ranking and values, and the same time when run side by side. The extra time was the ten parallel games queuing for the Mac's shared matrix hardware. Thinking per move is a fixed amount of work, so strength is unaffected.

## 2. Opening search (PC, 21,968 games, v5.5e-turbo against L6, finished 23:38)

| Colour | New line (placements) | Minus v5.6's line, 604 paired games | Shrunk |
|---|---|---|---|
| Blue | 11769, 23525 (L5, W5), then the engine's shortcut | +5.96, error 0.84 | +4.29 |
| Green | 21451, 24064 (Z5, W5), then the shortcut | +1.69, error 0.72 | +1.18 |
| Purple | 23808, 28431, 11667 (third piece L5 instead of X5) | +0.56, error 0.62 | +0.33 |
| Yellow | 24474, 28881, 21246 (third piece Z5 instead of X5) | +0.41, error 0.58 | +0.22 |

All four switch by the fixed rule. The first process stopped while saving its result (a type error after the last game); the corrected script read the same games.

## 3. First trained network in v6 (Mac, L6, the 400 seeds of part 1, read once, 26 December, 00:11)

`Cb` (network `v6b`, second look with 3 lines on turns 4 to 8): **+9.08 points, first places 41.0%.**
- **Minus Pro (A): +2.02 [+1.18, +2.87]**, first places +5.7 pp [+2.7, +8.6]; both halves (+1.67, +2.37) and all four colours positive.
- Minus today's network in the same role (C): +1.89 [+1.12, +2.66].
- Thinking time on turns 4 to 8: 0.36 s a move on the idle Mac, against 1.60 s for Pro.

By the fixed rule v6 goes on (needed: +0.3 over today's network). The training used none of these seeds. L6 only so far.

## 4. New opening in Pro (Mac, read once when both levels were complete, 26 December, 05:27)

| Level | Seeds | Pro (A) | Pro with the new opening (O) | Difference | First places |
|---|---|---|---|---|---|
| L7 | 200 | +3.46 | +3.22 | **−0.24 [−1.50, +1.01]** | +0.5 pp [−3.1, +4.0] |
| L8 | 35 | −2.59 | +0.34 | **+2.93 [+0.22, +5.67]** | +12.7 pp [+6.0, +19.9] |

By colour, L7 / L8: blue +0.14 / +7.59, green +0.63 / +5.31, purple −2.15 / −1.82, yellow +0.41 / +0.62. No illegal opening move.

**By the fixed rules:** L7 is within 0.6 of zero, so 200 more L7 seeds follow once, in the day. Until then the opening is undecided and stays out of tonight's combination (`OD` = Pro with v5.6's opening plus the second look). The search's gain with fast Blokee at L6 (+1.5 a game after shrinking, +6.0 for blue) did not carry over to Pro at L7. Purple is negative at both levels; its change was also the search's second weakest. That is an observation after the fact, not a rule.

## 5. Longer second look (PC, L6, the 400 seeds of part 1, read once, 26 December, 05:42)

`Cx` (network `v6b`, 12 lines instead of 3): **+8.82 points, first places 38.8%.**
- Minus Pro (A): **+1.76 [+0.89, +2.63]**, first places +3.5 pp [+0.4, +6.5]. A second set of games, on the other machine, with the same answer as `Cb`: v6 is ahead of Pro at L6.
- Minus the 3-line look (`Cb`): −0.26 [−1.14, +0.59]. Four times the replies bring nothing that 400 seeds can show, although the stored pairs preferred them (correlation 0.132 against about 0.12). **Three lines are enough for now;** the time is better spent elsewhere.

## 6. Second training

| Network | Held-out board later | Held-out final score | Move list agrees with the second look | Pairs, whole look, 12 lines |
|---|---|---|---|---|
| `v6b` (first training) | 0.8095 | 0.4504 | 63% | 0.132 |
| `v6c` (as planned) | 0.783 | 0.429 | 72% | 0.123 |
| `v6d` (move list only, judge held) | 0.8095 | 0.4507 | 72% | 0.135 |

`v6d` plays as `Cc`. 5,413 branched positions (32,478 games) were too few: held-out branched pairs got worse with every further step.

## 7. Pro with the trained second look (Mac, L6, the 400 seeds of part 1, read once, 26 December, 06:52)

`Db` (Pro's search on turns 4–8, then a second look at its top five by `v6b`, 3 lines): **+8.40 points, first places 39.8%.**
- Minus Pro (A): **+1.34 [+0.71, +1.97]**, first places +4.5 pp [+2.0, +7.0]. Both halves agree (+1.37 / +1.31).
- Minus the same player with today's network (`D`, +0.65): **+0.69 [+0.11, +1.29]**. The training helps here too, not only in the v6 shape.
- Minus v6 with the same network (`Cb`): −0.68 [−1.42, +0.07]. Pro's search on turns 4–8 adds nothing visible to the network alone, and takes about five times as long (D 1.77 s against Cb 0.355 s a move on the idle Mac).

By the fixed rule (more points at L6, new opening only if it gained at L7) the v5.7 candidate `OD` is `Db` with v5.6's opening. It plays L7 now. `Db` was chosen on these games, so its L6 figure is no proof for `OD`; only L7 counts.

## 8. Second training in games (PC, L6, the 400 seeds of part 1, read once, 26 December, 07:55)

`Cc` (network `v6d`: move list taught by the second look, judge held; 12 lines): **+8.65 points, first places 39.3%.**
- Minus Pro (A): **+1.59 [+0.74, +2.43]**, first places +4.0 pp [+0.9, +7.0]. The third v6 player in a row ahead of Pro at L6, all on the same 400 seeds.
- Minus the first training with the same 12 lines (`Cx`): −0.17 [−0.76, +0.43]. **Teaching the move list with the second look brought nothing that 400 seeds can show.** The list agrees with the second look more often (72% against 63%), but the second look already reads 16 moves and corrects the list itself.
- Minus `Cb` (first training, 3 lines): −0.43 [−1.31, +0.45].

Fixed rule (most points at L6 among `Cb` +9.08, `Cx` +8.82, `Cc` +8.65): **`P` = `Cb`**, the first trained network with 3 lines. It plays L7 on the PC and L8 on the Mac now. `P` was chosen on these games, so its L6 figure is somewhat flattered; L7 and L8 decide.

What this suggests for the next training: teaching only the move list is not the lever. What has paid so far is the first training as a whole (`v6b` against today's network: +1.89 at L6 with the same look), which changed the size, the judge and the move list together, so its parts are not separated.

## 9. v6 candidate at L8 (Mac, 35 paired seeds, 132,010,000–034, read once, 26 December, 09:00)

`P` (= `Cb`: first trained network, 3 lines, turns 4–8; Pro's search from turn 9; v5.6's opening): **+1.27 points [−0.62, +3.22], first places 17.9%.**
- Minus Pro (A, −2.59): **+3.85 [+1.20, +6.47]**, first places +4.3 pp [−2.9, +11.4]. All four colours positive (+4.8, +6.0, +3.0, +1.6). `P` was chosen at L6, so this block is a fair test.
- **Caution:** Pro had a weak block here. On the 35 other L8 seeds of its release test the same player had −0.83, so about −1.7 over 70 seeds. Against that average `P` would lead by about 3, not 3.9 (rough, not paired). The new opening's +2.93 (section 4) was measured against the same weak block and shares its luck.
- L9 and Ultra untested. 35 seeds.

## 10. Larger network `v6e` (192 wide, 12 blocks; not played yet)

| Network | Held-out board later | Held-out final score | Pairs, whole look, 3 lines / 12 lines | File |
|---|---|---|---|---|
| `v6b` (128 × 10, plays as `P`) | 0.8116 | 0.4526 | 0.128 / 0.132 | 14.5 MB |
| `v6e` (192 × 12) | 0.8157 | 0.4574 | 0.134 / 0.141 | 38.1 MB |

Slightly better on every reading, but the steps are small (from today's network to `v6b`: 0.766 to 0.810, pairs 0.078 to 0.128) and the network is 2.6 times as large. Export checked (64 of 64 same first move, margins within 0.02). Only games can say whether it is worth its time.

## 11. v5.7 candidate at L7 (Mac, 200 paired seeds, 132,000,000–199, read once, 26 December, 09:23)

`OD` (= `Db`: Pro's search on turns 4–8, then a second look at its top five by `v6b`, 3 lines; v5.6's opening): **+4.76 points, first places 26.6%.**
- Minus Pro (A, +3.46): **+1.30 [+0.41, +2.21]**, first places +1.7 pp [−1.3, +4.8]. Halves +0.96 / +1.65. Same size as at L6 (+1.34).
- L8 not played by this player. The written release rule for a combination asks for 400 fresh seeds at L7 and 50 at L8.
- Cost: one more look on turns 4–8 (about 0.2 s on Pro's 1.6 s with today's network) and the larger network in memory.

## 12. v6 candidate at L7 (PC 150 and Mac 50 paired seeds, 132,000,000–199, read once, 26 December, 09:46)

`P` (= `Cb`): **+4.94 points, first places 27.6%.**
- Minus Pro (A, +3.46): **+1.48 [+0.10, +2.88]**, first places +2.7 pp [−1.0, +6.4]. Halves +1.86 / +1.09, all four colours positive.
- Minus the v5.7 candidate (`OD`, +4.76): +0.18 [−1.11, +1.45]. **At L7 the two are level.**

**All levels, against Pro on the same seeds**

| Player | L6, 400 seeds (used to choose it) | L7, 200 seeds | L8, 35 seeds |
|---|---|---|---|
| v6 candidate `P` | +2.02 [+1.18, +2.87] | +1.48 [+0.10, +2.88] | +3.85 [+1.20, +6.47] |
| v5.7 candidate `OD` | +1.34 [+0.71, +1.97] | +1.30 [+0.41, +2.21] | not played |
| Pro with the new opening `O` | not played | −0.24 [−1.50, +1.01] | +2.93 [+0.22, +5.67] |

All three rows of a level share one block of Pro games, so they share its luck.

## 13. Time and memory on turns 4–8 (idle Mac, 12 positions, 26 December, 09:45)

| Player | Mean time a move | Peak memory in these positions |
|---|---|---|
| Pro (A) | 1.35 s | 273 MiB |
| v6 candidate (`Cb`) | 0.32 s | 72 MiB |
| v6 with the larger network (`v6e`, `Cf`) | 0.47 s | 124 MiB |
| v5.7 candidate (`Db`) | 1.58 s | 301 MiB |

The Mac was faster this morning than on the evening before (Pro 1.35 against 1.60 s), so compare only inside this table. v6 still runs Pro's search from turn 9, so its peak over a whole game is not measured here.
