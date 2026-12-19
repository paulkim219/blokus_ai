# v5.6 M11: search changes judged by strength per unit of time — plan (written 2026-12-18, before any M11 run)

Paul (2026-12-18): a change need not keep decisions identical; it is worth having if it gains more than spending the
same time on more `v5.5e-pro` search would. So every candidate is scored by **equivalent compute**: the time the
unchanged engine would need to reach the candidate's decision quality, divided by the candidate's time.

**Tool:** `examples/m9_check.rs` runs `v5.5e-pro` and the candidate back to back at every Blokee decision of M7c's
control games (same rng), recording move and wall time; `ml/m11_eval.py` scores it against the M9 trace of the same
decisions.
- Decision quality: agreement with the reference move, the 8× `v5.5e-pro` leader (M9).
- Incumbent curve: agreement at budget s (0.5×–4×) from the trace, which is exact for the unchanged engine; time at s =
  traced iterations × measured ms per iteration by own move.
- Equivalent compute > 1 means better than extending `v5.5e-pro`; points ≈ 0.55 × log2 (M8). Seed-bootstrap CI.
- Check of the method: `v5.5e-pro` at 1.5× budget run as a candidate must come out near 1.0.
- Known check from M9: the adaptive stop rule scores ×1.24 [1.12, 1.34] (development) and ×1.20 [1.09, 1.28] (held-out).

**Bias to keep in mind:** the reference is `v5.5e-pro`'s own 8× move, so a change that searches differently and
converges somewhere else (possibly better) is penalised. A candidate that passes gets a second, independent reference
before any game test (Pentobi's move at a high level at the same positions).

**First batch (development set, seeds 108,600,000–049, 3,051 decisions), all config-only:**

| Candidate | Change | Why |
|---|---|---|
| calib-1.5x | iterationScale × 1.5 | method check (expect ≈ 1.0) |
| icap-12-3, icap-8-2 | interior window 16 + 4√N → 12 + 3√N, 8 + 2√N | selection scans about 90 children per call (M10 profile) |
| icap-24-6 | → 24 + 6√N | the other direction |
| root-widen | root window grows 8 + 0.8√N instead of every legal move | the root is scanned every iteration |
| pcap-8, pcap-16 | rollout candidates per move 12 → 8, 16 | rollouts are 42% of time |
| pcut-64 | rollout cutoff 84 → 64 | shorter rollouts |

**Decision rule for the batch:** a candidate goes to the held-out set (seeds 108,600,050–099) only if its equivalent
compute on the development set has a lower bound above 1. On held-out it must again have a lower bound above 1. Then an
independent-reference check, then stacking with the adaptive stop rule, and only then a game test (its own
preregistration). Directions found here may be followed by a second batch of values on the development set.

## Amendment 1 (2026-12-18, 19:25 CT, after the first batch): independent reference

The first batch showed that the M9 reference is unusable for changes that alter the search path. The incumbent's
searches at every budget are prefixes of the reference search (same rng stream, 31), so a search on any other path
loses agreement for that reason alone: unchanged `v5.5e-pro` on rng stream 32 fell from 69.5% to 63.8% agreement
(×0.52), as low as the worst candidates. Every first-batch candidate scored below 1 for this reason.

Change, for all M11 scoring from now on: the reference is the 8× leader of a second trace of the same decisions on rng
stream 32 (`m9_trace` with `M9_PURPOSE=32`: `tmp/mac-m11/dev-trace32.jsonl`, held-out `heldout-trace32.jsonl`),
independent of the incumbent's searches (stream 31) and of the candidates' (stream 31). `ml/m11_eval.py --ref`.
Checks of the amended method: calibration `calib-1.5x` near 1.0; an rng-only control on a third stream (33) near 1.0
(the stream-32 control is not valid here, since it shares the reference's stream). The decision rule is unchanged.
The M9 adaptive rule is re-scored the same way on both sets.
