# v5.6 M11g: the adaptive stop rule in games — preregistered (2026-12-19, before any M11g game)

Approved by Paul on 2026-12-19: run the game test on the Mac alone, 3,200 seeds (chosen from 800 / 3,200 / 6,400 /
10,000, knowing the power figures below).

**Why.** M9's adaptive stop rule passed offline against two `v5.5e-pro` references on independent rng streams
(equivalent compute ×1.25 [1.02, 1.44] development, ×1.34 [1.16, 1.58] held-out; ≈ +0.2 points at M8's +0.58 per
doubling). The Pentobi level 9 reference (M11b) could not judge it: `v5.5e-pro`'s own agreement with Pentobi does not
respond to search budget. Only games can settle it.

**Arms** (`tmp/mac-m11g/configs/`):
- **control:** `v5.5e-pro`, M7c's `control.json` unchanged (checked by `cmp`).
- **adaptive:** the same with `time.adaptiveStop` {cap 2, z 65, minFraction 0.25, checks 32} added (M9 amendment 1's
  engine rule, `tmp/mac-m9b/configs/adaptive-z65.json`). Nothing else differs.
- Binary: `blokee-pentobi` built from this branch (`tmp/mac-m11g/bin`, commit in `COMMIT`), which has the option.

**Games:** Pentobi 31.0 level 7, book on, one process per seat, `blokee-pentobi` one-blokee, budget 300, 4 rotations,
10 games at once, the Mac alone (the chain waits for any Pentobi labelling to finish first).
- Seeds **108,600,000–799**: the control is M7c's control games (played 2026-12-17 with M7's pinned binary; reused as in
  M8; checksummed before and after); the adaptive arm is played here.
- Seeds **108,600,800–108,603,199** (unused; Mac's reserved block): 24 blocks of 100, both arms played here, control
  first in even blocks and adaptive first in odd blocks.
- **Check before any game:** this binary with the control config must replay M7c's control games on seed 108,600,000
  move for move (4/4); a failure stops the chain. (Without the option the engine reproduced all 6,079 M9 decisions.)
- Not time-matched by construction: the rule spends about 6% more iterations for about 0.6% more time (measured
  offline); ms/move per arm is reported.

**Power** (half-width about 0.5 points per 800 paired seeds, from M7c/M8): with 3,200 seeds the expected 95%
half-width is about 0.25 points; probability of a pass about 25% for a true +0.2, 75% for +0.4. A FAIL with a positive
estimate is therefore not evidence against a gain of +0.2.

**Rule** (the confirmation rule, `hq_tools.py confirm` style, 2,000 seed resamples): adaptive **passes** if the paired
margin difference (adaptive − control) over all 3,200 seeds has a 95% bootstrap lower bound **> 0** and the paired
first-place difference has an upper bound **≥ 0**. Read once, after all 3,200 seeds have both arms
(`engine-rs/scripts/m11g_read.py`); no interim reads.

**Descriptive:** reused seeds (000–799) and new seeds (800–3,199) separately; seeds excluding 000–099 (the positions M9
was tuned and held out on came from those games); ms/move per arm.

**Afterwards:** pass → the rule is a v5.6-pro component (Paul names versions). Fail → reported with its interval; the
rule stays parked for stacking with later gains, not dropped, unless the estimate is clearly negative.

Chain: `engine-rs/scripts/mac-m11g-chain.sh` (resumable), output `tmp/mac-m11g/`. About 41 hours.

**Result (2026-12-21, after all 3,200 seeds): FAIL.** Adaptive − control +0.05 [−0.19, +0.30], first place −0.2 pp
[−1.0, +0.6], at equal time (860 vs 862 ms/move). The offline +0.2 is not borne out. [Results](v56_m11g_adaptive_game_mac/README.md)
