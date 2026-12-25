# M12: v5.6 release games and the live level 9 test — result (Mac and PC, 2026-12-25)

Preregistration: [v56_m12_release_and_l9_test_preregistered.md](../v56_m12_release_and_l9_test_preregistered.md). Both chains ran 12:02 to 16:57 CT without failures or opening fallbacks. Every block was read once, after it was complete.

**Verdict: v5.6 passes its release rule. The live level 9 test says go.**

## v5.6 against v5.5e-pro
Points: the player's score minus the mean of the other three. Paired by seed; 95% ranges resample whole seeds.

| Opponent | Seeds | v5.5e-pro | v5.6 | Difference | First places |
|---|---:|---:|---:|---:|---:|
| L7 (PC) | 100 | +0.37 | +3.16 | **+2.79 [+1.07, +4.51]** | +5.2 pp [−0.4, +10.8] |
| L8 (Mac 27, PC 8) | 35 | −3.59 | −0.83 | **+2.76 [+0.38, +5.12]** | +2.5 pp [−3.6, +8.9] |

- **Rule:** L7 above 0, L8 not below −2.0, L7 firsts not down more than 3 pp. All three hold.
- **By colour, L7:** blue +5.5, green −0.3, purple +2.4, yellow +3.5. **L8:** blue +7.9, green +4.3, purple −3.8, yellow +2.7. One colour at L8 is 35 games a player, so these are noisy.
- **Time per game:** +2% at L7, +3% (Mac) and +4% (PC) at L8.
- **Compact memory:** 240 of 240 positions give the same search; peak 1,287 to 601 MiB; +2.5% time (limit 5%). Runs were noisy; an earlier probe measured +4.4%.
- The tested settings equal `engine-rs/configs/v5.6-pro.json` except for the network's device (CPU here).

## Level 9 chooses v5.6's turns 4 to 8 (against L7, 80 new seeds, Mac)

| | Points | First places |
|---|---:|---:|
| v5.6 | +3.09 [+1.76, +4.48] | 26.7% |
| v5.6 with L9 on turns 4 to 8 | +6.92 [+5.47, +8.40] | 31.4% |
| Difference | **+3.83 [+1.98, +5.67]** | +4.7 pp [−1.7, +11.2] |

- **Rule:** go at +1.0, stop at 0. **Go.** Halves of the seeds: +3.60 and +4.05; 52 seeds better, 28 worse.
- **Pairing holds** (`l9_check.py`): in 319 of 320 games the first difference is L9's first changed move; the other game is identical.
- **What L9 played** (1,600 decisions): Pro's first choice 30%, second 14%, third to fifth 19%, **outside Pro's top five 38%**. It changed 3.5 moves a game, 1.9 of them to a move outside the five.
- **Exploratory,** by the first changed move: second choice +4.4 [−0.9, +9.7] (49 games), third to fifth +3.5 [+0.2, +7.1] (95), outside the five +3.9 [+1.5, +6.2] (175). Later L9 moves are mixed in, so this does not show which kind of change earns the points.
- **This is not a score for v6.** L9 took 43 s a move (ten games at once). It measures the room for better moves at any cost, against L7 only.

## L7's choices at stored positions
Edge per disagreement: +0.65 [+0.25, +1.06] on the first set, +0.20 [−0.06, +0.45] on fresh M11g seeds, **+0.39 [+0.17, +0.61]** together. The rule's middle band: study why Pro chooses worse before training.

## What it changes for v6
A network that only re-orders Pro's best few moves cannot reach more than half of L9's changes. The list it judges must be wider, and the study should first find where L9's moves stand in Pro's full list.

Raw games: `tmp/m12` on the Mac, `~/Blokee-v56r/tmp/m12` on the PC (copy in `tmp/m12-pc`).
