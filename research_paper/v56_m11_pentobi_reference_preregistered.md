# v5.6 M11b: the adaptive stop rule against Pentobi level 9 — preregistered (2026-12-18, 21:45 CT, before any label is read)

**Why.** M9's adaptive stop rule (`time.adaptiveStop` {cap 2, z 65, minFraction 0.25, checks 32}) beats spending the
same time on more `v5.5e-pro` search, judged by agreement with an 8× `v5.5e-pro` search on an independent rng stream:
development ×1.25 [1.02, 1.44], held-out ×1.34 [1.16, 1.58] equivalent compute (M11 amendment 1). Both references are
`v5.5e-pro` itself, so the gain could be "agrees more with what `v5.5e-pro` would eventually think" rather than "picks
better moves". This check uses a stronger, independent engine as the reference. It is the last offline step before any
game test (M11 plan); no game is run here.

**Reference.** Pentobi 31.0 level 9 (`pentobi-gtp --level 9 --threads 1 --seed <game seed + 100·lone>`, opening
book `book_classic.blksgf`), asked with `reg_genmove` at each searched Blokee decision of M7c's control games, with the
archived game replayed into it (`engine-rs/examples/m11_pentobi.rs`). Smoke run (seed 108,600,000, 59 decisions,
labels not inspected beyond timing): about 20 s per decision.

**Positions** (M7c control games, `tmp/mac-m7c/games/confirm-pro-control.moves.jsonl`):
- A: development, seeds 108,600,000–049 (3,051 decisions; M9 trace exists);
- B: held-out, seeds 108,600,050–099 (3,028; M9 trace exists);
- C: seeds 108,600,100–149, new; D: 108,600,150–199, new; E: 108,600,200–249, new, labelled until the deadline.
For C–E, the same M9 trace (`m9_trace`, stream 31) is made first. Every set gets `m9_check` runs of unchanged
`v5.5e-pro` vs the adaptive rule (z 65, `tmp/mac-m9b/configs/adaptive-z65.json`) and vs `icap-12-3`, 10 threads,
run alone on the machine (time is measured).

**Deadline.** The chain (`tmp/mac-m11/night.sh`, caffeinated) stops labelling at 10:00 CT on 2026-12-19. The analysis
uses every decision labelled by then; labels are written per complete game, games are labelled in seed order, so a
partial set E is a seed-ordered prefix, independent of outcomes.

**Metric.** `ml/m11_eval.py --ref <pentobi labels>`: equivalent compute of the candidate against the incumbent's
budget curve (0.5×–4×, from the M9 trace, stream 31), agreement = the move equals Pentobi level 9's. Seed bootstrap,
2,000 resamples. All sets pooled (concatenated trace, check and label files).

**Primary endpoint:** the adaptive rule's equivalent compute vs Pentobi level 9, pooled over all labelled sets.
- **PASS:** lower bound > 1. The rule's gain carries to a stronger independent reference; next step is stacking and a
  game-test preregistration, for Paul's decision.
- **FAIL:** lower bound ≤ 1. Reported with the point estimate; the rule stays an offline result.
- If the incumbent's curve against Pentobi is too flat for equivalent compute (more than 10% of bootstrap samples
  outside the 0.5×–4× range, reported as NaN), the endpoint becomes the agreement difference (candidate − unchanged
  `v5.5e-pro` at 1×): lower bound > 0 is "positive, not quantified"; otherwise FAIL.

**Descriptive:** each set separately; the incumbent's agreement with Pentobi at 0.5×, 1×, 2×, 4× (how much more
`v5.5e-pro` search moves toward Pentobi at all); `icap-12-3` pooled (secondary candidate from M11, no decision attached);
`calib-1.5x` on set A as the method check (expect ≈ 1); the first-batch candidates on set A.

Results: `research_paper/v56_m11_search_changes_mac/` (section "Pentobi level 9 reference").

**Result (2026-12-19, 10:00 run end): FAIL by the rule, uninformative in substance.** 12,881 decisions labelled.
Equivalent compute undefined; agreement difference +0.2 pp [−0.3, +0.5]. `v5.5e-pro`'s own agreement with Pentobi
level 9 moves only +0.4 pp from 0.5× to 4× budget, and the method check fails (`calib-1.5x` ×0.63), so this reference
cannot detect search-efficiency changes. [Results](v56_m11_search_changes_mac/README.md#pentobi-level-9-reference-m11b-preregistered-v56_m11_pentobi_reference_preregisteredmd)
