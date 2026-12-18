# v5.6 M10: speed — first profile (Mac, 2026-12-18)

Plan: [v56_m10_speed_plan.md](../v56_m10_speed_plan.md). Profile only; no engine change yet.

**Setup:** `v5.5e-pro` (M7c `control.json`) normal searches at Blokee's decisions in M7c control games, seeds
108,600,000–002, one thread (`examples/m9_check.rs` built with line tables, `target-prof`), macOS `sample` for 90 s
(67,308 samples on the search thread). Summary by `engine-rs/scripts/sample_profile.py`: `profile1-search-thread.txt`;
raw: `sample1.txt.gz`.

**Where the search thread's time goes (inclusive):**

| Part | Share | Notes |
|---|---:|---|
| Rollouts (`Playout::run`) | 41.8% | `sample_moves` 32.3% (corner scans, `scan_corner` inlined), run itself 6.4% |
| Node initialisation (`shortlist`) | 26.1% | prior model `PriorModel::score` 14.9%, move generation 5.8%, sorting 3.8% |
| Child selection (`select`, inlined in `iterate`) | ~17% | RAVE + priorLog selection: `fastSelect` (S4) is off for pro |
| RAVE / last-good-reply updates after a simulation | ~5% | `iterate` lines 1300–1324 |
| Network (ONNX Runtime, CoreML) | 1.5% | the network is not the bottleneck at pro on the Mac |
| malloc/free, memset | ~2.5% | |

**Candidates (each must pass the identity test: same move and iteration count at all 6,079 M9 decisions):**
1. Selection with RAVE (~17%): an exact pruning bound like S4's `fastSelect`, extended to the RAVE/priorLog score, so
   edges whose best possible score cannot beat the current best are skipped. Identical by construction if the bound is
   valid; the largest single target.
2. Prior scoring at node initialisation (~15%): `score` is already bit-for-bit with a reference sum (S4); options are
   vectorising across moves while keeping each move's summation order, or caching statics per position.
3. Rollout corner scans (~25%): already optimised (S4/S6 windows); lower expected gain per hour.
4. Forced moves: `v5.5e-pro` spends its full budget when there is one legal move (1.8% of searched decisions, about
   0.6% of time); skipping the search is decision-identical. Small.

**Side finding:** ONNX Runtime 1.31's telemetry runs a worker thread in our processes that builds HTTP uploads
(`Microsoft::Applications::Events`, NSURLSession). Negligible CPU, but it is outbound telemetry from the engine; worth
disabling (environment or session option) separately from speed work.
