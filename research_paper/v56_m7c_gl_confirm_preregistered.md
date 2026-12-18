# v5.6 M7c: independent confirmation of M7's GL network (preregistered 2026-12-17; committed 10:55 CT as `3ca90445`)

Written and committed before any M7c game. M7's official result stays as recorded: **null** (no arm cleared its screen;
[v56_m7_late_mac](v56_m7_late_mac/README.md)). M7c is a new, separate test of one network, not a continuation of the M7 rule.

Approved by Paul on 2026-12-17: "give GL one independent confirmation run"; Mac alone, overnight-length run.

**Why.** GL scored +0.71 [−0.09, +1.49] against `v5.5e-pro` in M7's 300-seed screen, the largest network-arm estimate
of M6/M7, with positive point estimates in all four seat colours (exploratory). The same G1 network moved 0.67 points
between two 300-seed screens, so the screen alone cannot tell a real gain from noise.

**Power** (Paul's calculation from the 1,200 paired GL games): with 800 fresh seeds, the probability of a pass for a true
gain of +0.35 / +0.50 / +0.71 points is about 28% / 50% / 80%; expected 95% half-width about 0.50 points.

**Networks, frozen before this preregistration:**
- GL = M7's exported checkpoint, unchanged. `engine-rs/models/m7-gl.fp32.onnx`, sha256
  `795965c17a9392f19746dec40add3c34aa3cf8270e467abe7b1a9ee2affe719b` (matches the exporter's manifest; manifest
  committed alongside). Training checkpoint `m7-gl.pt` sha256 `426e4ab3…afb603`. Read-only copies of the ONNX files,
  `.pt`, resume state and training summary, with `SHA256SUMS`, are kept outside the repo in
  `/Users/paulkim/Blokee-checkpoints/m7-gl/`.
- Control = `v5.5e-pro` unchanged: M6/M7's `control.json` (`engine-rs/configs/v5.5e-pro.json` with the Mac's CPU
  network settings: device cpu, one thread), network `engine-rs/models/v5.5e-net.fp32.onnx`.
- GL's config is the control with only the model path changed (as in M7; now pointing at the committed copy).
- Binary: M7's pinned `blokee-pentobi` (built from `0f34853f`), same sha256.

**Checks before any confirmation game** (a failure stops the chain):
- both networks, the binary and the configs are checksummed (and again after the last game);
- the frozen GL from its committed path replays M7's GL screen games on seed 108,581,000 move for move (4/4).

**Games:** control and GL each play seeds **108,600,000–108,600,799** × 4 rotations (3,200 games each), Pentobi 31.0
level 7, book on, one process per seat, `blokee-pentobi` one-blokee, budget 300, 10 games at once. The Mac alone (the PC
is not used), the control first, then GL. Neither arm's games depend on the order or on load (fixed iterations and fixed
Pentobi levels); only ms/move does. These seeds have not been played by any run on the Mac or the PC (checked).
Chain: `engine-rs/scripts/mac-m7c-chain.sh`; output `tmp/mac-m7c/`. About 11–12 h.

**Rule** (the existing confirmation rule, `hq_tools.py confirm`, 2,000 seed resamples): GL **passes** if the paired margin
difference against the control has a 95% bootstrap lower bound **> 0** and the paired first-place difference has an upper
bound **≥ 0**.
- No interim reads or decisions: the results are read once, after both arms finish all 3,200 games.
- No pooling with the M7 screen; the M7 screen seeds are not reused.
- Descriptive only: per-seat-colour differences, ms/move per arm, the combined estimate with M7 (labelled as such).

**Afterwards:**
- Pass: GL is a v5.6-pro candidate (Paul names versions); next, whether the distillation cutoff can be improved.
- Fail: this distillation recipe (late-only search distillation into head 1) is closed; development moves to search
  improvements, with no further nights on small cutoff variations without stronger evidence.
- Either way, GL changes the network used at every move, not only late. A pass establishes that network's strength;
  it does not establish why it is stronger.

*Correction (2026-12-17 11:00 CT, after the identity check, before any confirmation result):* the header first said
"09:00 CT"; the preregistration was committed at about 10:55 CT (`3ca90445`). The chain started at 10:57; the GL identity
check passed 4/4 and the control's confirmation games started at 10:58. Nothing else changed.

**Result (added 2026-12-17 23:00 CT, after both arms finished):** FAIL. GL − control −0.28 [−0.77, +0.26], first place
−0.9 pp [−2.4, +0.7]. Late-only search distillation is closed. Details: [v56_m7c_gl_confirm_mac](v56_m7c_gl_confirm_mac/README.md).
