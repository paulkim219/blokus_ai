# v5.6 M8: how many points is extra search worth at pro? (preregistered 2026-12-17/18, before any M8 game)

Approved by Paul at about 23:35 CT on 2026-12-17, choosing the "time exchange rate" option for the night until 10:00 CT.

**Why.** Since `v5.5e-pro`, every equal-time pro arm has landed within ±0.8 points of the control (M1, M4, H3a, H4, M6,
M7); the one lead (GL) failed its confirmation (M7c, −0.28 [−0.77, +0.26]). Before choosing search improvements, we need
the scale: how many points against Pentobi L7 does a change in `v5.5e-pro`'s search budget buy? That bounds what a
realistic search change can achieve, and it is the value of a speedup (a 2× faster engine at equal time = the 2× arm).

**Measurement, not a screen:** there is no pass/fail rule and no candidate is selected. Results are reported as
estimates with 95% intervals.

**Arms** (each `v5.5e-pro` = M7c's `control.json` with only `search.iterationScale` changed; `tmp/mac-m8/configs/`):
- **P-2X:** `iterationScale` 417.6048 (×2).
- **P-HALF:** `iterationScale` 104.4012 (×0.5).

Not time-matched by design: Blokee's ms/move per arm is reported.

**Control: M7c's control games, reused** (`v5.5e-pro`, seeds 108,600,000–799 × 4 rotations, played 2026-12-17 on the Mac
with the same binary, config and network; file checksummed before and after). The control's games do not depend on
which arm they are paired with. Those seeds were used for M7c's GL test, but nothing about P-2X or P-HALF was selected on
them.

**Games:** Pentobi 31.0 level 7, book on, one process per seat, `blokee-pentobi` one-blokee, budget 300, 10 games at once,
M7's pinned binary (from `0f34853f`), the Mac alone.
1. P-2X on all 800 seeds (about 7.5 h).
2. Then P-HALF in 100-seed blocks from 108,600,000 upward. A block starts only if at least 45 min remain before 10:00
   CT. Only complete blocks are read; a block cut by the deadline is discarded.

Chain: `engine-rs/scripts/mac-m8-chain.sh`; read-out: `engine-rs/scripts/m8_read.py` (paired by seed, 2,000 seed
resamples, as `hq_tools.py`); output `tmp/mac-m8/`.

**Reported:**
- P-2X − control on all 800 seeds (primary estimate: points per doubling upward);
- control − P-HALF on the complete P-HALF blocks (points per doubling downward), with P-2X − control on the same blocks
  for a like-for-like comparison;
- first-place differences, ms/move per arm.

No interim reads; read once after the chain ends.

**How it will be used (descriptive):** a search change at equal time is worth about as much as the budget change with the
same points; a speedup of factor *f* is worth about log2(*f*) × the points per doubling. With a P-2X half-width of about
0.5, this measures the per-doubling gain to about ±0.5.

**Result (added 2026-12-18 11:00 CT, after the chain ended):** P-2X − control +0.58 [+0.09, +1.06] (800 seeds); control −
P-HALF +0.64 [+0.02, +1.26] (400 seeds, four complete blocks). About +0.6 points per doubling. Details:
[v56_m8_time_rate_mac](v56_m8_time_rate_mac/README.md).
