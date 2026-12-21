# v5.6 M11g: the adaptive stop rule in games — result (Mac, 2026-12-19 to 2026-12-21)

Preregistration: [v56_m11g_adaptive_game_preregistered.md](../v56_m11g_adaptive_game_preregistered.md). Chain ran
2026-12-19 12:19 to 2026-12-21 07:30 CT without failures; control identity 4/4; checksums identical before and after
(`check-before.log`, `check-after.log`). Read once at the end (`m11g_read.py`, `m11g-read.json`).

**Verdict: FAIL** (lower bound not above 0).

| Comparison | Seeds | Adaptive − control (margin) | First place |
|---|---:|---:|---:|
| **Primary, all seeds** | 3,200 | **+0.05 [−0.19, +0.30]** | −0.2 pp [−1.0, +0.6] |
| Reused M7c control seeds 000–799 | 800 | +0.04 [−0.42, +0.50] | −0.2 pp [−1.6, +1.4] |
| New seeds 800–3,199 | 2,400 | +0.05 [−0.22, +0.33] | −0.2 pp [−1.1, +0.7] |
| Excluding M9's seeds 000–099 | 3,100 | +0.04 [−0.19, +0.28] | −0.2 pp [−1.0, +0.6] |

Time: 860 vs 862 ms/move (reused seeds), 859 vs 859 (new blocks): equal time, as intended.

**Reading:**
- The offline prediction (equivalent compute ×1.25–1.34 ≈ +0.2 points at M8's +0.58 per doubling) is not borne out:
  the estimate is a quarter of it, and gains above about +0.3 are ruled out. It is not negative either.
- So agreement with an 8× `v5.5e-pro` search, even on an independent rng stream, overstates the game value of this
  change. Plausible reason: the rule moves effort to decisions where the top two moves are close, which is where
  matching the 8× choice is easiest to improve and matters least for the result.
- Per the preregistration the rule is not dropped (estimate not negative) but stays parked; it should not be counted
  as +0.2 in any stacking plan. Any future offline filter built on 8× agreement needs a game-calibrated conversion
  before its estimates are trusted.
