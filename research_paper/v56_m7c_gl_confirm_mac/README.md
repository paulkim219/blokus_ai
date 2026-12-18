# v5.6 M7c: GL confirmation (Mac, 2026-12-17) — FAIL

Preregistration: [v56_m7c_gl_confirm_preregistered.md](../v56_m7c_gl_confirm_preregistered.md) (`3ca90445`, time
correction `26f5d810`, both pushed before any confirmation game finished). Raw output: `tmp/mac-m7c/`; game records,
configs, logs and the confirmation JSON are archived here.

Frozen GL (`engine-rs/models/m7-gl.fp32.onnx`, sha256 `795965c1…`) against unchanged `v5.5e-pro`, seeds
108,600,000–799 × 4 rotations (3,200 games per arm), Pentobi 31.0 L7, Mac alone, 10 games at once. Control games
10:58–16:59 CT, GL 16:59–22:56. Checks: GL identity 4/4 against M7's screen games before the run; networks, binary and
configs had the same checksums before and after.

## Result (rule: paired lower bound > 0 and first-place upper bound ≥ 0)

| | Advantage vs L7 [95% CI] | First place | ms/move |
|---|---|---|---|
| control (`v5.5e-pro`) | +0.95 [+0.48, +1.39] | 0.228 | 862 |
| GL | +0.67 [+0.21, +1.13] | 0.218 | 849 |

**GL − control: −0.28 [−0.77, +0.26]; first place −0.9 pp [−2.4, +0.7]. FAIL.**

Descriptive only (not part of the rule):
- By Blokee's seat colour: blue +0.06 [−1.14, +1.30], yellow −0.16 [−1.00, +0.69], purple +0.26 [−0.62, +1.16],
  green −1.29 [−2.29, −0.29]. The screen's "positive in all four colours" did not hold.
- M7 screen and M7c combined (1,100 seeds, pooled only for description): −0.01 [−0.43, +0.41].
- Equal cost, as designed (849 vs 862 ms/move, both played on an otherwise idle Mac).

## Reading

The M7 screen's +0.71 did not replicate: the fresh-seed estimate is −0.28, and the interval excludes the screen's
point estimate. With the screen's own noise (G1 moved 0.67 points between two blocks), this is what a selection effect
looks like: GL was the best of three arms on 300 seeds. Pooled over all 1,100 seeds, GL is level with `v5.5e-pro`.

As preregistered, **late-only search distillation into head 1 is closed**, and v5.6 development moves to search
improvements. No further runs on cutoff variants. M7's late-prior findings stand as they were: the network's late prior
helps (NONET −0.45), and the base blend is about right (RIB +0.08).
