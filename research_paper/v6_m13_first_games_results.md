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
