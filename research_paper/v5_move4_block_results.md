# v5.5e-pro move-four next-seat blocking (M4B): results

Preregistration: [v5_move4_block_preregistered.md](v5_move4_block_preregistered.md). Frozen variant r = 0.3, g = 1.0 (the primary variant switched only 5.7% of development games). Data, configs and scripts: [v5_move4_block_mac/](v5_move4_block_mac/).

**Verdict: fail. The rule costs Pro points on fresh seeds, and the blocking line is closed.** On run F (400 fresh seeds, 1,600 games) Pro's paired margin changed by **−0.28 [−0.53, −0.03]** per game. The interval excludes zero on the losing side. In the 179 switched games, the next seat lost only 0.39 points; Pro lost 1.51 and the other two opponents gained 1.63 each. Run D, the development replay, was flat (+0.03 [−0.14, +0.21]). Neither run supports extending the rule to moves 4–7.

## Run F (deciding)

Seeds 108,700,000–108,700,399, never used before. The control was played in full: 1,600 games, Pentobi 31.0 L7, budget 300, finished 03:44 CT. The probe re-ran Pro's fourth-move search in every game and reproduced the recorded move in **1,600 of 1,600**. The engine's rule matched the read-out's Python copy at the frozen variant in 1,600 of 1,600. (`F-rates.json` reports `engine_agrees_with_python_at_primary: false`. That field compares against r = 0.5, g = 2.0, but the F probe was run at the frozen variant, so the comparison doesn't apply.) The rule cost at most 1.8 ms against a median search of 2,701 ms, so this is equal time. The variant switched 179 games (11.2%; D 12.1%). The arm replayed those 179 games. Every one followed its control up to the switch ply and played the switched move there.

| Endpoint (run F) | value |
|---|---|
| **Primary: paired margin Δ, all 1,600 games** | **−0.28 [−0.53, −0.03]** |
| First-place share Δ | +0.001 [−0.008, +0.009] |
| Pass (lower bound > 0 and first-place upper bound ≥ 0) | **no** |
| Mean Δ per switched game | −2.47 (SD 14.6) |
| Pro's own score Δ, switched games | −1.51 |
| Next seat's score Δ, switched games | −0.39 |
| Other two opponents' score Δ, switched games | +1.63 each |

By Pro's seat (mean Δ per switched game): blue −8.56 (30 games), green −2.82 (38), purple −1.80 (55), yellow +0.35 (56).

**Reading.** On fresh boards the switched moves did not even hurt the next seat much (−0.39, against −1.19 in D). They did cost Pro its own points, and the other two opponents gained. Taking the two runs' switched games together (615), the mean change is about −0.5 per switched game. Blocking one more percent of the next seat's placements, at the cost of the search's preferred move, is not worth it at move four. The diagnostics' gap between Pro and L7 (Pro removes 1.5 pp fewer of the next seat's placements) is real, but this way of closing it costs more than it saves. Per the agreed plan, a clear null closes the blocking line. No 800-seed confirmation and no moves 4–7 extension.

## Run D (development, descriptive only)

The archived controls of M1, M4 and M6 (900 seeds, 3,600 games). Identity checks first: (a) with the rule off, the new build replayed 4 archived control games exactly; (b) the arm replayed 8 non-switching control games exactly (after one invalid attempt, see below). The probe reproduced the recorded fourth move in 3,600 of 3,600 games. The arm then replayed the 436 switched games (12.1%). Every arm game followed its control up to the switch ply and played the switched move there.

| | value |
|---|---|
| Paired margin Δ, all 3,600 games | **+0.03 [−0.14, +0.21]** |
| First-place share Δ | +0.002 [−0.003, +0.007] |
| Mean Δ per switched game | +0.28 (SD 15.5) |
| Pro's own score Δ, switched games | +0.07 |
| Next seat's score Δ, switched games | **−1.19** |
| Other two opponents' score Δ, switched games | +0.28 each |

By Pro's seat (mean Δ per switched game): blue +1.29 (92), green −1.22 (82), purple +0.81 (134), yellow −0.04 (128). By archive: M1 +1.59 (135), M4 −0.54 (134), M6 −0.12 (167). By how much more the switched move blocked than the leader: under 2 pp −1.4 ± 1.8 (80 games), 2 pp or more +0.66 ± 0.81 (356). By the candidate's visit share: under half the leader's visits +0.43 ± 1.07 (195), half or more +0.15 ± 1.02 (241). None of these splits is distinguishable from zero.

**Reading.** The rule does what it is built to do: the next seat ends 1.2 points lower in switched games. But Pro's own score barely moves (+0.07), and the other two opponents pick up most of what the next seat loses. The net margin gain per switched game is about +0.3, one fiftieth of the per-game SD. That is far below the +1.8 per switched game that run F was powered to detect. The development data gave no reason to expect F to pass, and F did not.

**Invalid first attempt at check (b).** The first attempt passed the Pentobi options to the harness as one shell word (a zsh quoting error), so the harness used its defaults (Pentobi level 9). The mismatch was caught in the logs, those games were discarded, and check (b) was rerun from a bash script with the correct options: 8 of 8 identical. Run F's control and check (a) were launched correctly and are unaffected.
