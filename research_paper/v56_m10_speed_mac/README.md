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

## Selection bound: not viable for pro (checked 2026-12-18)

Second profile with `select`, `backup`, `update_amaf`, `leaf_value`, `node_for`, `enter_node` kept out of line
(`profile2-noinline.txt`): `select` 17.3% self, `update_amaf` 4.7%, prior scoring 15.5%, rollouts 42%. Within
`select` no line exceeds 2.3%: the cost is the per-edge loop itself, over **about 90 edges per call** on average
(the root keeps every legal move, `rootFull`/`rootNoWidening`, and interior windows are 16 + 4√N).

Ceiling on skipping edges with a bound (instrumented builds, not committed; 8 games, about 65 million selections,
counting edges whose bound is below the final best score, i.e. with perfect visiting order):

| Bound on an edge's score | Edges that could be skipped |
|---|---:|
| sound, no child read: max value (1.55 observed, 1.6 range) + exploration + history (`bound-check-sound.log`) | **0.1%** |
| exact Q of the edge (would need per-edge caching with dirty flags) + exploration + history bound (`bound-check-exactq.log`) | 11.9% |

Reason: with priorLog selection every edge's score sits close to the current maximum (each edge is chosen again as
soon as its exploration term lifts it there), and Q's possible range (about −0.55 to 1.55) is wider than the gaps
between edges. An S4-style bound therefore cannot work for the RAVE/priorLog configuration; even exact Q would skip
only one edge in eight while adding bookkeeping to every simulation. Dropped.

What remains for decision-identical speed is per-edge arithmetic and memory layout in `select` (caching
√(p/p_max) per edge, hoisting configuration branches, keeping child visits/values next to the parent's edge arrays),
vectorising `PriorModel::score` across moves, and the rollout scans — each worth a few percent of total time at most.
