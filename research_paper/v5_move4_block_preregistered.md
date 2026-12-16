# v5.5e-pro move-four next-seat blocking (M4B): preregistration

Written 2026-12-15 23:55 CT and committed before any M4B game, probe or arm replay. Branch `v5-move4-block` (from `hybrid-h2b` `fb231e74`). Motivation: [v5 Pro diagnostics](https://github.com/paulkim219/blokus_ai/tree/v5-pro-diagnostics/research_paper/v5_pro_diagnostics_2026_12_15). The seat after Pro gains 3–9 points. Pro blocks the next seat less than Pentobi L7 on its own moves 4–7, and not at all less on 8–15. On 256 identical fourth-move boards, Pro removed 8.62% of the next seat's legal placements and L7 removed 10.10% (−1.48 pp [−2.37, −0.60]; largest in green, where Pro kept about 16 more own placements).

## The rule (one variant, frozen by the mechanical rule below before any arm game)

Config `search.nextSeatBlock = {ownMove: 4, visitRatio: r, minGainPp: g}`. Absent means off, and the engine is unchanged. It applies only on the seat's fourth own move (`own_moves == 3`), and only when that move came from the tree search (not the opening heuristic, the packer or the network-only paths). Moves 1–3 and every other move are untouched.

1. Let `L` be the search's first-ranked move. The candidates are ranks 2–4 with real root visits ≥ `r` × `L`'s visits.
2. A candidate is eligible only if its piece has the same size (cell count) as `L`'s, and the mover's own legal placements on the board after it are at least as many as after `L`.
3. For each move `m`, `block(m)` = 100 × (next seat's legal placements before − after `m`) / (next seat's legal placements before). The next seat is the following seat in turn order.
4. Take the eligible candidate with the largest `block`; ties go to more visits, then to the better rank. Promote it to first place, and so play it, if `block(c) − block(L) ≥ g`. Otherwise keep `L`.

The computation is move generation on copies of the board. It uses no random numbers and no search state, so a decision where the rule does not switch is identical to the control's.

**Parameters.** Primary variant r = 0.5, g = 2.0 pp. The trigger rate is measured on the development boards (all 3,600 archived control games, below) before any arm game. If fewer than 10% of games switch, use r = 0.3, g = 1.0 instead. If more than 50% switch, use r = 0.7, g = 3.0. No other tuning. The frozen variant and its development trigger rate are committed before the first arm game.

## Control and equal time

The control is `v5.5e-pro` with the network on the Mac's CPU (ONNX Runtime 1.31.1, one thread): the archived `control.json`, sha1 `61a8e5d8`, as in M1, M4 and M6. The arm is the same config plus `nextSeatBlock`. The rule's cost is measured in the probe. If it is under 1% of a move-four search's time, it is treated as equal time without calibration. Otherwise this is reported and the screen is labelled not equal-time. Budget 300, book on, one Pentobi 31.0 L7 process per Pentobi seat, 4 seat rotations, opening randomisation unchanged (top 3 over the first 8 plies; Pro's fourth own move is ply 12 or later).

## Replaying only the games where the rule switches

Blokee plays fixed iterations and Pentobi plays fixed levels with per-seat seeds. A game's moves are therefore fixed until the rule first changes a move. Procedure:

1. **Probe:** for every control game, replay the recorded moves to Pro's fourth own move and re-run that search with the game's random state. The probe's first-ranked move must equal the recorded move in **every** game; otherwise stop. Record whether the rule switches and to which move.
2. **Arm:** play only the switched games with the arm config. Every other game is the control game, with difference 0.
3. **Identity checks:** (a) with `nextSeatBlock` absent, the new build replays 4 archived control games exactly; (b) the arm replays 8 non-switching control games exactly, move for move. Any mismatch stops the screen.

## Runs

- **D (development; descriptive only):** the archived controls of M1 (108,010,000–299), M4 (108,510,000–299) and M6 (108,581,000–299): 900 seeds, 3,600 games. The diagnostics came from these games, so they decide nothing.
- **F (deciding):** 400 fresh seeds, 108,700,000–108,700,399, 1,600 games. The control is played in full, then probed, then the arm plays the switched games. Never used before.

## Endpoints (run F)

- **Primary:** Pro's paired margin (score minus the mean of the three opponents), arm minus control, averaged over all 1,600 games (non-switching games count as 0). 95% interval from 2,000 bootstrap resamples of whole seeds (four rotations).
- **Pass:** primary lower bound > 0 and the first-place-share difference's upper bound ≥ 0 (no clear first-place loss).
- **Secondary (descriptive):** the switch rate; the mean difference over switched games; the difference by Pro's seat; the next seat's score difference and the other two opponents'; the first-place difference.
- **Power, stated in advance:** with switch rate f and a per-switched-game paired SD of σ, the half-width is about 1.96·σ·√f/√1600. At σ ≈ 20 and f = 0.3 that is ±0.54, so run F detects about +0.55 points per game (about +1.8 per switched game) or more.

**Deadline.** Work stops at 08:30 CT on 2026-12-16. If F is incomplete, the read-out uses completed seeds only (all four rotations probed and, where switched, replayed). It is labelled *interim*, not a decision, and the run is resumable.

This is a single-tier screen at L7. A pass justifies an 800-seed confirmation on fresh seeds and a check that the switched move does not merely hand points to the other two opponents. It is not a promotion.

## Frozen variant (2026-12-16 00:12 CT, before any arm game)

Probe of all 3,600 development games (D): the search reproduced the recorded fourth move in **3,600 of 3,600** games, and the engine's rule agrees with the read-out's Python copy on every game. Switch rates: r = 0.5, g = 2.0 switched **206 (5.7%)**, below the 10% floor; r = 0.3, g = 1.0 switched 436 (12.1%); r = 0.7, g = 3.0 switched 87 (2.4%). By the rule above, the **frozen variant is r = 0.3, g = 1.0**. Rule cost: at most 2.1 ms against a median move-four search of 2,915 ms (under 0.1%), so this is equal time. Arm config: control plus `search.nextSeatBlock = {ownMove: 4, visitRatio: 0.3, minGainPp: 1.0}`. Probe records: `tmp/m4b/probe/D-probe.jsonl` (archived with the results).
