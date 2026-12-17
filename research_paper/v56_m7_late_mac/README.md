# v5.6 M7: the late-game network prior at the pro tier (Mac, 2026-12-17)

Preregistration: [v56_m7_late_preregistered.md](../v56_m7_late_preregistered.md) (commit `0f34853f`, written before any M7
game or training step). Raw output: `tmp/mac-m7/` (games, configs, pinned binary, caches, training and export logs).

Setup as M6: Mac M4 Pro, network on the CPU (ONNX Runtime 1.31.1, one intra-op thread), Pentobi 31.0 level 7 with its
book, one process per seat, `blokee-pentobi` one-blokee, budget 300, 4 rotations, 10 games at once. Screen seeds
108,581,000–299 × 4 seats. The control is M6's archived `v5.5e-pro` games on those seeds; today's build reproduced them
move for move (4/4 on seed 108,581,000, with and without `lateOwnMove` 9 at the base blends).

## Screen (rule: paired 95% lower bound > 0)

Control (`v5.5e-pro`, M6's archived games): advantage +0.51 [-0.24, +1.23], first place 0.213.

| Arm | Arm adv. [95% CI] | Paired Δ vs control [95% CI] | First place | First Δ [95% CI] | Cleared |
|---|---|---|---|---|---|
| P-L9-NONET (no network from own move 9) | +0.06 [-0.71, +0.81] | -0.45 [-0.93, -0.00] | 0.194 | -2.0 pp [-3.6, -0.3] | no |
| P-L9-RIB (late blends 1.0) | +0.59 [-0.09, +1.29] | +0.08 [-0.30, +0.47] | 0.214 | +0.1 pp [-1.5, +1.5] | no |
| GL (late-only distillation) | +1.22 [+0.46, +1.94] | +0.71 [-0.09, +1.49] | 0.219 | +0.6 pp [-1.9, +3.0] | no |

**Null by the preregistered rule: no arm clears, so no confirmation was run.** The chain finished at 08:37 CT.

Descriptive comparisons on the same 1,200 games (not part of the rule):

| Comparison | Paired Δ [95% CI] | First Δ [95% CI] |
|---|---|---|
| P-L9-RIB − P-L9-NONET | +0.54 [+0.09, +0.97] | +2.0 pp [+0.3, +3.6] |
| GL − G1 (M6's archived G1 games) | +0.80 [-0.07, +1.62] | +2.0 pp [-0.6, +4.5] |
| GL − GM (M6's archived GM games) | +1.12 [+0.28, +1.88] | +1.2 pp [-1.4, +3.8] |
| GM − G1 (M6, for reference) | -0.32 [-1.14, +0.49] | +0.8 pp [-1.7, +3.2] |

## Held-out test games (head-1 cross-entropy / top-1; descriptive)

`late` = the seat's own moves ≥ 9 of the same test games.

| Network | L7 teacher (Pentobi's move) | Gen-1 pro visits | Gen-1 pro visits, late | Gen-1 turbo visits | Gen-1 turbo visits, late |
|---|---|---|---|---|---|
| h1-A (`v5.5e-net`'s checkpoint) | 2.108 / 0.379 | 2.473 / 0.438 | 2.223 / 0.462 | 2.279 / 0.556 | 1.966 / 0.571 |
| G1 (all moves, 83/17) | 2.099 / 0.384 | 2.376 / 0.472 | 2.163 / 0.476 | 2.203 / 0.574 | 1.941 / 0.565 |
| GM (all moves, 50/50) | 2.091 / 0.382 | 2.362 / 0.471 | 2.154 / 0.474 | 2.214 / 0.571 | 1.946 / 0.565 |
| GL (own moves ≥ 9 only) | 2.088 / 0.383 | 2.408 / 0.456 | 2.158 / 0.472 | 2.246 / 0.555 | 1.935 / 0.568 |

GL trained 15,000 steps on the Mac's GPU (MPS, 3.3 h); best validation loss at step 9,000 (5.898), the checkpoint that
was exported, as GM. Batch shares: turbo 0.5623, pro 0.0619, L7 0.1542, L8 0.0387 (as G1), late experts 0.1523 +
0.0306 = 0.1829 (G1's expert total). GL is the best of the four on Pentobi's L7 moves and on late turbo visits, and worse
than G1/GM on all-move visits, as intended: early positions got no expert targets. The late gain over G1 is small
(0.006 nats on turbo-late; pro-late 2.158 vs G1 2.163).

## Time per Blokee move (ms; descriptive)

Mean over Blokee's searched moves (book moves excluded); own moves are 0-based, so "≥ 9" is where the late options apply.

| Arm | All | Own moves < 9 | Own moves ≥ 9 | Load while playing |
|---|---|---|---|---|
| control (M6) | 1353 | 2145 | 736 | M6 training on the GPU |
| G1 (M6) | 899 | 1530 | 480 | none |
| GM (M6) | 902 | 1535 | 479 | none |
| P-L9-NONET | 1252 | 2111 | 581 | GL training on the GPU |
| P-L9-RIB | 899 | 1535 | 481 | none |
| GL | 896 | 1535 | 474 | none |

Training on the GPU slows the CPU games by about 40%, so only same-load rows compare: NONET's late moves are about 21%
cheaper than the control's (581 vs 736), with early moves unchanged. RIB and GL cost the same as G1/GM, as designed.

## Reading

- **The late network prior matters, and the current blend is about right.** Removing it from own move 9 costs about
  half a point (NONET −0.45, lower bound at −0.00) and 2 pp of first places, even though those moves get cheaper. Giving
  it full weight (RIB) changes nothing (+0.08 [−0.30, +0.47]). RIB beats NONET by +0.54 [+0.09, +0.97]. Because both
  P-arms play the control's moves until own move 9, their intervals are narrower than the network arms'.
- **GL is the strongest network arm so far but does not clear.** +0.71 [−0.09, +1.49] vs the control; +0.80 over G1
  and +1.12 over GM on the same seeds. Its held-out late fit improves only slightly over G1 (0.006 nats on turbo-late
  visits) while its all-move fit gets worse, so the held-out losses do not explain a strength gain of this size. The
  same G1 network moved 0.67 points between two 300-seed blocks (H4's PC screen +0.58, M6 −0.09), so +0.71 is within
  screen noise. Read it as a lead, not a result.
- Three arms, no multiplicity correction (as preregistered); a confirmation of GL would be a new, separately
  preregistered run, not part of M7.

## Possible next steps (not run)

- **GL confirmation**: GL vs `v5.5e-pro` on fresh seeds 108,600,000–799 (unused), pass = paired lower bound > 0 and
  first-place upper bound ≥ 0. About 2 × 5.7 h on the Mac (both arms are new games on fresh seeds), or one night split
  with the PC when it is reachable.
- If GL confirms: a GL variant with a later or earlier cut (own move ≥ 6 / ≥ 12) to locate where the distillation
  pays, before naming anything.
