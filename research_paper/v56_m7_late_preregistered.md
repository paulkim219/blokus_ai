# v5.6 M7: does the late-game network prior matter for strength? (preregistered 2026-12-17 01:10 CT)

Written and committed before any M7 training step or M7 game. The two identity games below were played first, as checks only.

Approved by Paul on 2026-12-17: "run experiments on this Mac until 10AM CT with what's next" (v5.6 as the primary effort).

**Why.** The v5.6 pilot ([v56_teacher_search_mac](v56_teacher_search_mac/README.md)) found that a v5.5e-pro search adds +0.10 nats per decision (+0.16 deeper) over the `v5.5e-net` teacher head in predicting Pentobi L5–L7. The gain is almost all from own move 9 on (own moves 12–14: +0.29), and the teacher head was itself trained on Pentobi L7/L8 moves. Two questions, at the pro tier:
- does the network's prior matter for strength late in the game, in either direction?
- does distilling search into head 1 help when the distillation targets only the late game?

H4's G1 and M6's GM distilled root visits from all moves and did not clear: G1 −0.09 [−0.90, +0.69], GM −0.41 [−1.15, +0.37].

**Setup** as M6:
- Mac M4 Pro;
- network on the CPU (ONNX Runtime 1.31.1, one intra-op thread);
- Pentobi 31.0 level 7, book on, one process per seat;
- `blokee-pentobi` one-blokee, budget 300, 4 rotations, 10 games at once.

Code: this commit, i.e. the v5.6 branch with `hybrid-h2b` merged, plus `native.net.lateOwnMove`. Raw output: `tmp/mac-m7/`.

**Control: M6's archived control games, reused.** These are `v5.5e-pro` with device cpu: M6's `control.json`, byte-identical, on M6's screen seeds 108,581,000–299 × 4 rotations.

**Identity check** (done before this preregistration):
- today's build played the control on seed 108,581,000 (4 games), reproducing M6's archived games move for move (4/4);
- with `lateOwnMove` 9 and late blends equal to the base blends (0.5/0.5) it also reproduced them (4/4).

Every arm plays the same 300 seeds × 4 seats and is paired with the archived control.

**New engine option** `native.net.lateOwnMove` (default 0: off). On the root seat's own moves from that one on, `lateRootBlend` and `lateInteriorBlend` replace `rootBlend` and `interiorBlend`. A late blend of 0 skips that network call altogether.

**Arms**, each the control with one change:
- **P-L9-NONET:** `lateOwnMove` 9, `lateRootBlend` 0, `lateInteriorBlend` 0. From own move 9 the search uses the fitted prior only, with no network calls.
  - Equal iterations, not equal time: the arm is cheaper late. Its ms/move is reported.
  - A loss means the late prior helps. A win means it hurts, even at lower cost.
- **P-L9-RIB:** `lateOwnMove` 9, `lateRootBlend` 1.0, `lateInteriorBlend` 1.0. From own move 9 the network's softmax replaces the prior wherever it is applied.
  - The same network calls, so equal time by construction, as M1.
  - M4's P-RIB applied the same change at all moves and did not clear.
- **GL** (late distillation): G1's recipe as in M6:
  - `train_v3.py`, warm start from `h1-A.pt`, 15,000 steps, batch 512, lr 1e-3, EMA 0.999, no AMP;
  - self-play caches `turbo`/`pro` and teacher caches `L7`/`L8`;
  - the same loss weights and validation rule.

  The only change is the expert (root-visit → head 1) data:
  - restricted to the seat's own moves ≥ 9 (`ml/torch/m7_late_cache.py`): `cache-1-turbo-late` has 217,019 of 433,019 records, `cache-1-pro-late` 43,697 of 86,897;
  - its total batch share is held at G1's 0.1829 (new flag `--expert-total-share`);
  - early positions then get no expert targets, and late positions about twice G1's.

  Device and export:
  - trained on the Mac's GPU (MPS), as GM;
  - exported on the Mac with the same exporter (onnx 1.17.0 from a side directory; the PC is unreachable tonight). A Mac export of G1's checkpoint matches the PC's G1 ONNX outputs within 1e-5;
  - the same architecture, so equal time by construction (H4's rule).

**Screen rule** (as M6):
- An arm **clears** if its paired difference against the control has a 95% bootstrap lower bound above 0 (2,000 seed resamples, `hq_tools.py screen`).
- No multiplicity correction (three arms).
- Of the cleared arms, the one with the largest point estimate is selected.

**Descriptive:**
- GL − G1 and GL − GM on the same seeds (M6's archived arm games);
- ms/move per arm;
- held-out losses of h1-A, G1, GM and GL (`m6_heldout.py`).

**Order and deadline:**
- the CPU plays P-L9-NONET, then P-L9-RIB, while GL trains on the GPU; then GL;
- everything stops at **10:00 CT on 2026-12-17**.

**Confirmation:** if an arm clears and time remains, its confirmation starts: control and arm on **800 fresh seeds 108,600,000–799**, pass = paired lower bound > 0 and first-place upper bound ≥ 0.
- It is paused at 10:00, resumable, and read only when complete.
- These seeds are unused in the prereg files, scripts and docs as of today. The Mac's reserved block extends to 108,000,000–108,699,999.

A pass is a pro candidate; Paul names versions. Nulls are reported as nulls.

**Result (added 2026-12-17 08:45 CT, after the chain finished):** null. No arm cleared: P-L9-NONET −0.45 [−0.93, −0.00],
P-L9-RIB +0.08 [−0.30, +0.47], GL +0.71 [−0.09, +1.49]; no confirmation was run. Details:
[v56_m7_late_mac](v56_m7_late_mac/README.md).
