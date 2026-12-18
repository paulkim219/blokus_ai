# v5.6 M8: points per search-budget doubling at pro (Mac, 2026-12-18)

Preregistration: [v56_m8_time_rate_preregistered.md](../v56_m8_time_rate_preregistered.md) (`8f08b088`, pushed before any
M8 game). A measurement, not a screen. Raw output: `tmp/mac-m8/`; games, configs, logs and the read-out are archived here.

`v5.5e-pro` with only `search.iterationScale` changed, against M7c's reused control games (seeds 108,600,000–799 × 4,
same binary, config and network; checksums identical before and after). Pentobi 31.0 L7, the Mac alone.
P-2X: 800 seeds, 00:11–07:17 CT. P-HALF: four complete 100-seed blocks (108,600,000–399), 07:17–09:52; block 4 was not
started (under 45 min left).

| Comparison | Seeds | Points [95% CI] | First place [95% CI] |
|---|---:|---|---|
| **P-2X − control** (primary) | 800 | **+0.58 [+0.09, +1.06]** | +0.2 pp [−1.4, +1.9] |
| control − P-HALF | 400 | +0.64 [+0.02, +1.26] | +2.7 pp [+0.6, +4.8] |
| P-2X − control, same 400 seeds | 400 | +0.37 [−0.35, +1.04] | −0.8 pp [−3.2, +1.6] |

Blokee ms/move: P-HALF 406, control 862, P-2X 1,663 (0.47× / 1.93× the control).

*Correction (2026-12-18, found by Paul):* these figures skip the first four entries of `blokeeMs` (`m8_read.py`, as
`hq_tools.ms_per_move` and so every M-series table), which drops the first searched move (own move 3). Counting every
searched move: P-HALF about 452, control 962, P-2X 1,856 ms (Paul's reproduction: 449 / 957 / 1,846); the ratios barely
change (0.47× / 1.93×).

*Further checks by Paul (2026-12-18, from this archive):* ½× to 2× on the 400 common seeds gains +1.01 [+0.30, +1.73],
about +0.50 per doubling. With M8's paired variance, +0.30 needs about 4,550 seeds per arm at 80% power; a 300-seed
screen detects about +1.17 (more pessimistic than the reading below). Pro spends 51.8% of its thinking time on own moves
4–7, which also hold 78.8% of the first move differences between the control and P-2X.

## Reading

- **One doubling of search is worth about +0.6 points against L7**, in both directions (halving costs +0.64, doubling
  gains +0.58), so the gain is roughly linear in log budget over 0.5×–2×, with no sign yet of saturation.
- For comparison, Pentobi's L7 → L8 step is about 2.9 points (stage 2 benchmark); closing it by search budget alone
  would need about five doublings (~30× compute).
- **Consequence for screening:** a 300-seed pro screen (half-width about 0.8, MDE80 about 1.1) only detects changes worth
  about two doublings (4× compute) at equal time. An equal-time search change worth +0.3 — a 40% speedup's worth — needs
  roughly 3,000+ seeds per arm to detect. Every equal-time pro arm since `v5.5e-pro` (all within ±0.8) is consistent
  with gains of that size or none; the screens could not have told.
- **Value of speed:** at equal wall time, a speedup of factor *f* is worth about 0.6 × log2(*f*) points (a 1.5× faster
  engine about +0.35, 2× about +0.6). This is the yardstick for engineering speed work against search changes.
- Caveat: one opponent level (L7), one budget range, one machine; the per-doubling rate may differ at turbo or ultra.
