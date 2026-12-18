# v5.6 M10: decision-identical speedups — plan (written 2026-12-18, before profiling)

Priority 2 after M9 (Paul, 2026-12-18). Goal: make `v5.5e-pro`'s search faster **without changing any decision**, so
no game test is needed to establish that it is not weaker; the gain is converted to strength at equal time by raising
the budget, worth about 0.55 × log2(speedup) points (M8).

**Identity check (the acceptance test for every change):** `examples/m9_check.rs` runs the old and new engine at
every Blokee decision of M7c's control games, same rng; a change is decision-identical if every move *and* every
iteration count matches on the M9 development set (3,051 decisions) and the held-out set (3,028). Bitwise-identical
search trees are not required where floating-point summation order changes, but then the move and iteration count must
still match on all 6,079 decisions, and the change is listed as "numerically different" in the write-up.

**Speed measurement:** wall time of the same searches, old vs new back to back per decision (m9_check alternates the
order), 10 searches at once as in games, with a seed-bootstrap CI on the time ratio. Also single-thread.

**Steps:**
1. Profile (`sample` on a release build with line tables) single-threaded and at 10 threads on archived positions,
   separately for own moves 3–7 (51.8% of thinking time) and 8+; split time into network evaluation (ONNX Runtime),
   rollouts, tree selection/expansion, move generation and allocation.
2. Known candidate: forced moves (one legal move) currently get a full search; skipping it is decision-identical by
   construction (about 1.8% of searched decisions, late, cheap; small).
3. Candidates from the profile, one change at a time, each with its identity check and time ratio.
4. Thread scaling (several searches per move) is a separate benchmark, as Paul asked; not part of M10.

**Output:** a table of changes with identity result and measured speedup; the combined engine becomes the base for
M9's adaptive rule and any later game test, which would then be one test of the stack.
