# Hybrid line: preregistered gates

Each stage of `research_paper/v5_hybrid_cpu_gpu_plan.md` gets its gates written here before it is measured.
Results go in `research_paper/v5_hybrid_results.md`.

## H0: plumbing and measurement (written 2026-11-19, before any H0 measurement)

Branch `hybrid-h0`, from `v5-high-budget` at `5b57f48`. Built and run on the PC (WSL2 Ubuntu, Ryzen 7 9700X,
RTX 4080). No games against Pentobi and no strength claims in H0.

**Network.** `ml/torch/results/resnet2-b8w96-g36k-s0.pt` (E5's selected network; sha256 `31f1b371…`, the same
file on the Mac and the PC).

**Test records.** Every record of the test games of `ml/data/selfplay-v41u-300` (games 19,000–19,999, the
test split `train.py` used), read as `serve.py` reads them.

### Gates

| # | Gate | Pass |
|---|---|---|
| G1 | ONNX export, fp32, all protocol-2 outputs (64 logits by candidate slot, 0 on padding; 12 utilities) | Max abs difference ≤ 1e-3 against PyTorch fp32 on the CPU (no TF32), on logits and on utilities separately, on every test record. Checked with ONNX Runtime's CPU provider and its CUDA provider with TF32 off (fp32 means fp32). The CUDA provider with TF32 on (its default) is reported, not gated. |
| G1h | Same, fp16 export | Reported, not gated (max and 99.9th percentile abs difference, top-1 agreement) |
| G2 | Rust feature encoding against `ml/torch/features.py` | All six model inputs (planes, hands, footprints, piece ids, mask, seat) equal, element for element, on every test record (at least a few thousand). Tolerance: none (the inputs are 0/1 floats and integers). |
| G3a | Identity, parity tests | `cargo test --release` passes, in the default build and in the build with the `ort` feature |
| G3b | Identity, mirror | A mirror match prints 0.00 [−0.00, 0.00] with the new binary (default build and `ort` build) |
| G3c | Identity, against the parent commit | With no new config keys, the new binaries (default and `ort`) produce byte-identical `blokee-selfplay` output (shard and `games.jsonl`) and identical `blokee-match` games (every seat's score by seed) to binaries built from `5b57f48`, on fixed seeds, one thread; and `examples/s4_identity` dumps are byte-identical on recorded positions |
| G3d | End to end, socket against in-process | A `native.net` root-prior config run once through `serve.py --protocol 2` and once through the in-process evaluator on the same positions: per-position outputs within 1e-3 when both run exact fp32 (server on the CPU, `ort` CPU provider). The CUDA pair (server under its defaults, `ort` CUDA) is reported, not gated, because PyTorch's default cuDNN convolutions use TF32. Whether whole games stay identical is reported as a fact. |
| G4 | Cost curve | Measured, no pass mark: µs per position and positions per second at batch 1, 2, 4, …, 512; fp32 and fp16; `ort` CUDA, `ort` CPU (threads stated) and the `serve.py` socket; network only, and end to end from Rust positions (encoding and host-device copies included). Also first-call warm-up and GPU memory. |

### Rules

- **What H0 passes.** G1, G2, G3a–G3d pass and G4 is measured. If a gate fails, the report says so and why;
  no gate is relaxed after the measurement.
- **Timing.** The PC runs nothing else heavy during G4 (checked with `ps` and `nvidia-smi` before and after).
  Each batch size runs a warm-up, then repeats for at least 1 s or 50 calls, whichever is longer; the median
  call time is reported, with the 10th and 90th percentiles.
- **Determinism.** H0 has no asynchronous search; every network call is synchronous.
- **Evaluator off.** With no `native.net.evaluator` key (or no `native.net` block), the engine takes exactly
  the code paths it took before.

## H1: data, network v3 and the engine interface (written 2026-11-19, before training and before any gate is read)

Branch `hybrid-h1`, from `hybrid-h0` at `ed144ea`. Everything runs on the PC (WSL2 Ubuntu, Ryzen 7 9700X
8 cores / 16 threads, RTX 4080, 15 GB for WSL). No games against Pentobi are scored and no strength is
claimed in H1; the Pentobi games below are data.

**What was done before this was written.** Record format v3, the Pentobi self-play mode, the network-v3
code, the training, gate and parity scripts and the engine's v3 evaluator were written and smoke-tested;
the pilot ran (below) and the main data collection started at 15:20 with the sizes and seeds below.
Smoke runs (a 400-step network on the pilot data) were used only to debug: training read train and
validation games, the gate script was dry-run on the **validation** split, and the parity script read
pilot records (a numerical check, not a quality metric). No test-split metric of any network was
computed.

### Data

**Record format v3** (`engine-rs/src/record_v3.rs`; `blokee-selfplay --format v3`): per decision, the
position (bitboards, hands, last pieces), the mover, **every legal move** with its **real** root visits
and root prior, the root's mean backed-up value for all four seats, the root's real visit count, the
iterations and the game's final scores. `initVisits` / `interiorInitVisits` are virtual: they enter
selection's Q only and are never added to `child_visits` or a node's visits (`V12Search::select`,
`backup`), so the stored visits need no correction; they sum to the root's visits, which the reader
checks. Pentobi decisions are the same format with visits 1 on the move played (source 4, `teacher` =
level), converted from `blokee-pentobi --moves-out` by `examples/h1_moves_v3.rs`.

**Pilot** (`engine-rs/scripts/h1-pilot.sh`, binaries `8379697` pinned in `tmp/h1/bin-data`; 15:02–15:19):

| Source | Games | Parallel | Wall | Rate | Peak memory (system) |
|---|---:|---:|---:|---:|---:|
| `v5.3-turbo` self-play | 160 | 16 threads | 193 s | ≈ 2,990 games/h | 3.3 GB |
| `v5.3-pro` self-play, lazy layout | 32 | 16 threads | 414 s | ≈ 280 games/h | 6.0 GB |
| Pentobi level 7, all four seats, one process per game | 32 | 16 games | 153 s | ≈ 750 games/h | 4.9 GB |
| Pentobi level 8, the same | 14 | 14 games | 261 s | ≈ 190 games/h | 9.8 GB |

The pro config is `v5.3-pro.json` from `v6-native-engine-e4` (sha256 `81b25794…`, byte-identical to the
Mac's `tmp/v57/pro/configs/W1D-ET.json`) with `interiorCap.lazy` true (`8ce4228c…`); eager and lazy
wrote byte-identical v3 shards on 2 games. `v5.3-turbo.json` is `924fcaf1…`. Pentobi 31.0, opening
book `book_classic.blksgf` on, one thread, seeded with the game seed.

**Corpus** (`engine-rs/scripts/h1-data.sh`, same pinned binaries; projected ≈ 31 h in total, under the 48 h
limit, so no hand-back):

| Source | Seeds | Games | Projected |
|---|---|---:|---:|
| `v5.3-turbo` self-play, budget 300, first 8 plies from the top 3 (`blokee-selfplay` defaults) | 105,100,000–105,122,159 (pilot 105,100,000–159) | 22,160 | 7.4 h |
| Pentobi level 7 self-play | 105,300,000–105,306,031 (pilot –031) | 6,032 | 8.0 h |
| `v5.3-pro` self-play (lazy), budget 300, as turbo | 105,200,000–105,202,431 (pilot –031) | 2,432 | 8.6 h |
| Pentobi level 8 self-play | 105,400,000–105,401,513 (pilot –013) | 1,514 | 7.9 h |

Pilot games are part of the corpus (same binaries, configs and seed blocks). If a run fails or must be
cut, the report says so; games already written are kept.

**Old corpus (arm B only).** `~/Blokee/ml/data/selfplay-v41u-300` and `expert-iteration/gen-0`…`gen-7`
(36,000 games, v2 records, read only): positions with value, utility and ownership targets; no policy.

**Splits, by game seed, for every corpus:** last digit 9 → test, 8 → validation, else training. The old
corpus is training only. Test games are read by `ml/torch/h1_gates.py` only, once, on the selected
network.

### Network v3 and training

- **Architecture** `resnet3-b8w96` (`ml/torch/model.py`, `ResNet3`, 1,665,900 parameters): E5's `b8w96`
  trunk (13 planes in the mover's frame, four relative hands, the absolute seat); value MLP as E5
  (margins, 4 × 3 utilities, search value); ownership as a 1×1 convolution; **two policy heads over all
  placements**, each a (91, 20, 20) map: 91 piece-orientations × the top-left corner of the placement's
  bounding box in the mover's frame (`ml/torch/policy_index.py`; 30,433 of the 36,400 slots are
  placements). Head 0 (`policy`) trains on the v5.3 searches' root visits, head 1 (`teacher`) on
  Pentobi's moves (levels 7 and 8 pooled).
- **Losses** (`ml/torch/train_v3.py`): policy heads: cross-entropy over the **legal moves only** (log-softmax
  over the legal mask, recomputed on the GPU from the board and checked equal to the engine's legal
  sets), on search records (head 0) or teacher records (head 1) with at least 2 legal moves; margins
  MSE (units of 20 squares); utility margin and rank BCE, first cross-entropy; search value 2 × Huber
  (δ 0.5) on the mover's root value (reward units); ownership cross-entropy. Weights: policy 1, teacher
  1, margins 1, margin 0.5, rank 0.5, first 0.25, search 2, ownership 0.25. Each head's loss is the mean
  over the rows that carry its target.
- **Training:** AdamW, lr 1e-3, cosine with 500 warm-up steps, weight decay 0.01, batch 512, gradient
  clip 1, EMA 0.999 (evaluated and saved), fp32 (PyTorch's default TF32 convolutions), seed 0,
  **30,000 steps**, validation every 1,000 steps.
- **Validation set:** every record of the validation games of the new corpora, pooled and subsampled
  uniformly to 40,000 records (seed 0). Validation loss = the training loss's weighted sum of per-head
  means on it.
- **Arms:** **A**, the four new corpora, batches drawn uniformly over their training records; **B**, the
  same with 25% of every batch (128 records) from the old corpus (value, utility and ownership only).
- **Selection:** within an arm, the EMA checkpoint with the lowest validation loss. Between arms, B is
  selected only if its best validation loss is lower than A's by at least 0.5%; otherwise A. The
  selected network is exported with `ml/torch/onnx_export_v3.py`.

### Offline gates (test split; `ml/torch/h1_gates.py`)

| # | Gate | Pass |
|---|---|---|
| H1-G1 | Pentobi level 7's move in the network's top 40 (teacher head; legal moves; ties in expectation as N11) on held-out level-7 decisions at a seat's own moves 3–8 (3 to 8 pieces already placed), ≥ 2 legal moves | Rate ≥ 0.55 and its 95% bootstrap lower bound (resampling games) > 0.45, the upper end of D1's 42–45% |
| H1-G1b | The same rate against v5.3's fitted prior (`ml/v5-prior-weights.json`, the bands every v5.3 config carries; N11's tooling) on the same decisions | Paired difference network − prior: 95% bootstrap lower bound > 0 |
| H1-G2 | Mean log-likelihood of level 7's move per decision, own moves 3+, network (teacher head, temperature 1, softmax over the legal moves) against the fitted prior (temperature 1, as N11 scores it) on the same decisions | Paired difference: 95% bootstrap lower bound > 0 |
| H1-G3 | On held-out `v5.3-turbo` self-play games, searched records with ≥ 2 legal moves: R² increment of the network's mover margin head over the search's root value (the root's mean value for the mover) for the mover's final `score − mean(others)`, linear with intercept, as `ml/torch/fuel.py` | Point estimate ≥ +0.061 (E5's margin-head increment); 95% interval by game (300 resamples) reported |

- Bootstrap: 2,000 resamples of whole games (seeds), seed 0, for G1, G1b and G2.
- **G1 versus G1b.** D1's 42–45% is the rate of the v4.2 engine's 40-move ordering shortlist. N11 measured
  v5.3's fitted prior at 0.804 top-40 on held-out level-7 moves 3–8 (in Blokee-vs-Pentobi games), so G1
  as written is a low bar; G1b, against the prior the network would replace, is the informative one.
  Both are reported.
- Reported, not gated: the same tables by band (0–2, 3–8, 9–14, 15+, 3+); the visits head (head 0) on
  G1/G2; G3 on the `v5.3-pro` test games; validation curves of both arms.

### Engine interface (built and parity-tested only; no matches)

| # | Gate | Pass |
|---|---|---|
| H1-E1 | Network-v3 ONNX export (fp32) against PyTorch fp32 on the CPU (no TF32), 20,000 records in file order of a v3 run (`ml/torch/h1_parity.py`): ONNX Runtime CPU and CUDA (TF32 off), all 36,400 logits of both heads and the 12 utilities; the engine's path (`examples/h1_v3_eval.rs`: Rust encoder, `net_v3.rs` table, ONNX Runtime from Rust, CPU and CUDA with TF32 off) on every legal move's logits and the utilities | Max abs difference ≤ 1e-3 in each; the engine's policy table equals `policy_index.py` element for element; `evaluate_moves` equals the raw session outputs bit for bit; the training-time board encoder equals `features.Encoder.board` exactly. fp16 and TF32 reported |
| H1-E2 | Identity with the network off (`engine-rs/scripts/h1-identity.sh` against the parent build `~/Blokee-h0-base`) | H0's whole G3 suite passes again (self-play shards and `games.jsonl` byte-identical for `v4.2-ultra` and `v5.3-turbo`, `blokee-match` games identical, `s4_identity` dumps identical, mirrors 0.00); `--format v2` spelled out is byte-identical; `--format v3` plays the same games; `blokee-pentobi` one-blokee at level 1 plays identical games; `cargo test --release` passes in the default and `ort` builds |
| H1-E3 | Network on at weight 0: the selected network at `rootBlend` 0 inside `v5.3-turbo` (ort build, CUDA) | Plays exactly `v5.3-turbo`'s games (4 seeds × 4 rotations, every field but timing and names) |

**Config changes** (no behaviour change without `native.net`): `native.reward` "rank" is allowed with
`native.net` (the value channel then uses the rank head, clamped to the rank reward's range); a v3
network may run with `native.candidates`, and without `valueVisits` with `native.rave` and
`native.selection`; `valueVisits` is refused with `initVisits`; `interiorVisits` (interior prior, v3 only)
is new. `engine-rs/README.md`, "Network v3".

### Rules

- What H1 passes is reported gate by gate; a failed gate is reported with its numbers, nulls as nulls,
  and no gate is changed after it is read.
- If the corpus has to be cut (time or a failure), training uses what was collected and the report says so.

## H2: the network-v3 prior inside the v5 tree (in force; written 2026-11-25 before any H2 game)

Approved by Paul on 2026-11-25 ("Yes, start H2 on the PC"). Drafted at the end of H1 (`63d27a0`) and finalised
here with H1's results; changes from the draft: a third turbo arm (T-RI), the turbo interior-call budget, the
development steps written out, and the run order. Branch `hybrid-h2` from `hybrid-h1` at `86062da`. Runs
unattended on the PC: `engine-rs/scripts/h2-chain.sh`.

**Question.** At equal wall time on the PC, does the H1 network's policy as a prior inside the v5 tree make
`v5.3-turbo` and `v5.3-pro` stronger against their tier's Pentobi level?

**Network.** H1's selected network, arm A (`tmp/h1/train/h1-A.pt`, sha256 `5a05ca0b…`), exported fp32 ONNX
`tmp/h1/onnx/h1-selected.fp32.onnx` (`409668db…`); `ort` CUDA provider, TF32 off; policy head "teacher"
(the head H1-G1/G2 passed on: level-7 top-40 0.973 at own moves 3–8, +0.96 nats per decision over the fitted
prior). Synchronous calls (batch 1, measured 1.27 ms median on CUDA in H1), one search thread per game.

**Arms** (the tier's config plus a `native.net` block, temperature 1; written by
`engine-rs/scripts/h2_calibrate.py` to `tmp/h2/configs`, unnamed):

| Tier, opponent | Arm | Network use |
|---|---|---|
| turbo, Pentobi level 6 | control | `engine-rs/configs/v5.3-turbo.json` unchanged |
| | T-R50 | root prior, `rootBlend` 0.5 |
| | T-R100 | root prior, `rootBlend` 1.0 |
| | T-RI | root prior 0.5 and the interior prior (`interiorVisits` T_turbo, `interiorBlend` 0.5) |
| pro, Pentobi level 7 | control | `v5.3-pro.json` (`81b25794…`, eager layout) unchanged |
| | P-R50 | root prior, `rootBlend` 0.5 |
| | P-RI | root prior 0.5 and the interior prior (`interiorVisits` T_pro, `interiorBlend` 0.5) |

**Development steps** (before any game; searches on recorded positions only, no game seeds: the 150
positions `p4_cost` takes from `tmp/h0/x1-l6a.moves.jsonl`, the lone Blokee seat's decisions at own moves 3+,
budget 300, the RNG seed fixed per position; tool `engine-rs/examples/h2_cost.rs`, which adds the network
evaluations per searched move and one untimed warm-up search per config):

1. **T.** At the tier's own `iterationScale`, for T in 64, 128, …, 16,384: the mean network evaluations per
   searched move (root call included) of the interior arm. **T is the smallest value with at most 1 + 8
   (turbo) or 1 + 40 (pro) evaluations per searched move**; if none, 16,384. Rationale: about 10% (turbo) and
   5% (pro) of the move's time at 1.27 ms per call.
2. **Equal wall time.** On the otherwise idle PC, one thread, control and arm search the same positions in
   turn (as `p4_cost`); the arm's `iterationScale` is multiplied by control ms / arm ms and re-measured until
   the ratio of mean ms per position is within **0.97–1.03** (the band used since round 8), at most 6 rounds;
   if it does not converge the chain stops and reports. The network's calls are inside the timed search. T is
   fixed before calibration and not changed by it.
3. **Smoke games** on development seeds, not results: each arm plays 1 seed × 4 rotations (turbo seed
   105,490,000 vs level 6; pro seed 105,590,000 vs level 7) to check that it loads and plays.

**Screen.** Lone seat against three Pentobi 31.0 seats of the tier's level, one `pentobi-gtp` process per
Pentobi seat with seat-derived seeds, book on, one thread each, budget 300, 4 rotations per seed (the
benchmark's protocol), binaries pinned in `tmp/h2/bin`. **N = 300 seeds** per config: turbo **105,500,000–
105,500,299**, pro **105,600,000–105,600,299**. The control plays the same seeds. 12 games at once at turbo,
7 at pro (memory).

- Advantage of a game: the lone seat's score minus the mean of the three Pentobi seats. First place: 1/k
  when the lone seat is among the k top scorers, else 0.
- Paired difference arm − control: per seed, the mean over its four rotations of the per-game difference on
  the same seed and seat; 95% percentile bootstrap over seeds, 2,000 resamples, seed 0
  (`engine-rs/scripts/h2_report.py`).
- **An arm clears** if its paired difference has a lower bound above 0. At most one arm per tier, the cleared
  one with the larger point estimate, goes to confirmation; none cleared → **null** for that tier, no
  confirmation.

**Confirmation** (runs automatically when a screen clears): the selected arm and the control on **800 fresh
seeds**, turbo **105,700,000–105,700,799** (level 6), pro **105,800,000–105,800,799** (level 7), same protocol.
**Pass** (the standard acceptance rule): paired difference lower bound above 0 **and** the paired first-place
difference's upper bound ≥ 0. A passing arm is a candidate for its tier's next version: Paul decides and names
it; nothing is named or added to `engine-rs/configs` here.

**Order.** Development steps, smoke games, turbo screen, turbo confirmation if any, pro screen, pro
confirmation if any, read-out. Projected PC time: development ≈ 1.5 h; turbo screen ≈ 0.7 h (4 configs);
turbo confirmation ≈ 1 h; pro screen ≈ 11.5 h (3 configs × ≈ 3.8 h); pro confirmation ≈ 20 h. Screens only
≈ 14 h; everything ≈ 35 h.

**Reported, not gated:** each config's advantage against Pentobi; in-match ms/move (own moves 5+); network
evaluations per searched move and the calibrated `iterationScale` (development steps); GPU power and
utilisation sampled by `nvidia-smi` every 5 s during each run.

**Rules.** No gate changes after a game is read. Interrupted runs resume seed by seed (Windows restarts);
the report states any interruption. Anything beyond H2 (H3 onward, naming, a new tier config) waits for Paul.

**Seed blocks used by H2:** 105,490,000 (turbo smoke), 105,590,000 (pro smoke), 105,500,000–299,
105,600,000–299, 105,700,000–799, 105,800,000–799. H1 used 105,100,000–105,401,513; 110,000,000–110,299,999
stay reserved for the squeeze benchmark.

## H2b: the network at nano, lite and base (in force; written 2026-11-30 before any H2b game)

Approved by Paul on 2026-11-30 ("Let's try the network at the other tiers"). Branch `hybrid-h2b` from `a0bc09b`.
Same design as H2; runs unattended on the PC: `engine-rs/scripts/h2b-chain.sh`. Ultra is not run (a costed
proposal is in `docs/HYBRID_HANDOFF.md`).

**Network.** The H2 network, now committed as `engine-rs/models/v5.5e-net.fp32.onnx` (a byte copy of
`tmp/h1/onnx/h1-selected.fp32.onnx`, sha256 `409668db…`), teacher head, fp32, TF32 off.

**Tiers, controls, opponents:** nano = `v5.3-nano` vs Pentobi level 1; lite = `v5.3-lite` vs level 3; base =
`v5.3` vs level 5 (the tier's level, `docs/BENCHMARK.md`). Controls unchanged.

**Arms** (prefix N, L, B for nano, lite, base; configs written by `engine-rs/scripts/h2b_calibrate.py`):
- **R100**: root prior, `rootBlend` 1.0 (H2's confirmed turbo setting), temperature 1.
- **RI**: root prior 1.0 plus the interior prior (`interiorBlend` 0.5, `interiorVisits` T), only if an affordable
  T exists (development step 1).
- **NO** (nano and lite only): the **network-only move**, new in this stage (`native.net.networkOnly`): no tree
  search; each decision the opening shortcut or packer does not take is one network call over every legal move,
  and the highest-logit move is played (the harness's opening sampling of the top 3 on plies < 8 applies as to any
  ranked list). A position with one legal move is played without a call.

**Development steps** (before any game; searches on recorded positions only, no game seeds: 600 positions sampled
as `p4_cost` samples them from `tmp/h0/x1-l6a.moves.jsonl`, own moves 3+, budget 300, fixed RNG seed per position,
one thread unless stated; tool `examples/h2_cost.rs` with an untimed warm-up per config):
1. **Interior budget and T.** Control ms on the positions; budget B = floor(0.1 × control ms / 1.27 ms) interior
   calls per move (1.27 ms: H1's batch-1 CUDA call). If B ≥ 1, T is the smallest of 16, 32, …, 16,384 whose mean
   network evaluations per searched move (8 threads; counts only) is at most 1 + B; if B = 0 or no T qualifies,
   RI is **not run** at that tier and the report says why.
2. **Backend per arm, by measurement.** Each arm at the control's `iterationScale` with the `ort` CUDA provider and
   with the CPU provider on one thread, on the same positions with the control, one thread: the lower mean arm ms
   decides the arm's backend.
3. **Equal wall time** as H2: the arm's `iterationScale` is multiplied by control ms / arm ms until the ratio is in
   **0.97–1.03**, at most 6 rounds. If the arm is still over 1.03 at the minimum search (one iteration), it is
   **infeasible** and not run. The NO arm has no search to scale: it runs if its ratio is at most 1.03 (it may use
   less time than the control, never more); otherwise it is infeasible.
4. **Smoke games** on development seeds (not results): each runnable arm 1 seed × 4 rotations, nano 106,010,000,
   lite 106,020,000, base 106,030,000.

**Screen and confirmation**, as H2: lone seat vs three Pentobi 31.0 seats of the tier's level, per-seat processes
with seat-derived seeds, book on, budget 300, 4 rotations; 12 games at once. **N = 300 seeds** per config: nano
**106,100,000–299** (level 1), lite **106,200,000–299** (level 3), base **106,300,000–299** (level 5); the control on
the same seeds. An arm clears if its seed-paired advantage difference (2,000 bootstrap resamples over seeds, seed 0)
has a lower bound above 0; the cleared arm with the largest point estimate per tier goes to **confirmation on 800
fresh seeds**: nano **106,400,000–799**, lite **106,500,000–799**, base **106,600,000–799**, automatically. **Pass**:
paired lower bound above 0 and the first-place difference's upper bound ≥ 0. A passing arm is a candidate for its
tier's next version; Paul decides and names it. No cleared arm → null for the tier.

**Order and time:** naming identity (below), then nano, lite, base, each: development steps, smoke, screen,
confirmation if any. Projected ≈ 3–5 h in all (games at these levels take seconds).

**Reported, not gated:** each config's advantage against Pentobi; in-match ms/move (own moves 5+; with several games
sharing the GPU, the network arms' in-match times include waits for the shared session); the backend and
`iterationScale` chosen; GPU power.

**Also in this stage (not a gate of H2b): naming identity.** On 2026-11-30 Paul named H2's confirmed arms
`v5.5e-turbo` (= T-R100) and `v5.5e-pro` (= P-RI). The named configs differ from `tmp/h2/configs` only in the
model path. Check on development seeds 106,000,000–001 (2 seeds × 4 rotations, `blokee-match` against the
tier's v5.3 control, CUDA for both): each named config plays the same games as its H2 config.

**Run notes.** The prereg commit `e685060` was made before any H2b game; its push to GitHub was pending (this
session's push was refused) and was done by the coordinator from the Mac on 2026-11-30 (`be2c53a`), with Paul's approval.

**Seed blocks used by H2b:** 106,000,000–001, 106,010,000, 106,020,000, 106,030,000, 106,100,000–299,
106,200,000–299, 106,300,000–299, 106,400,000–799, 106,500,000–799, 106,600,000–799 (all fresh; no earlier use of
106,000,000+ found in the prereg files, the tracker, the benchmark doc or the scripts of any branch on 2026-11-30).

## The hybrid queue after H2b (written 2026-11-30, before any of these stages' games)

Approved by Paul on 2026-11-30 ("Let's run all of the next experiments on the PC, we can queue them after the other tiers
are done"), and reordered the same day for his goal: **a pro model that beats Pentobi level 7 by a wide margin**, so that
ultra can be expected at Pentobi's top level ("we need to focus on having a pro model that outperforms Pentobi by quite a
lot"). Ultra itself is on hold (Paul: "with a strong pro model I am confident that that will translate to a good ultra
model"). The queue (`engine-rs/scripts/hybrid-queue.sh`, branch `hybrid-h2b`) runs on the PC after H2b, stage by stage;
`tmp/queue/SUMMARY.txt` shows each stage's state, the best pro so far and every benchmark score.

**Common to every stage** (unless the stage says otherwise): the H2 protocol. Equal wall time by calibration on
recorded positions (0.97–1.03 of the control's ms, one thread, 150 positions, `hq_tools.py calibrate`); smoke games on
development seeds (not results); a screen of 300 seeds × 4 rotations against the tier's Pentobi level (pro: level 7,
7 games at once; turbo: level 6, 12 at once), paired with the control on the same seeds and seats; an arm clears if the
paired difference's 95% bootstrap lower bound is above 0; the cleared arm with the largest point estimate is confirmed
on 800 fresh seeds; **pass** = paired lower bound above 0 and first-place upper bound ≥ 0. A passing pro arm becomes
the **best pro** (`tmp/queue/best-pro.json`), is benchmarked (stage 2's protocol) and is the control of the next pro
stage; it is a candidate only: **Paul names versions**, nothing is added to `engine-rs/configs`. New engine code is built
and tested as steps between matches; no build, test or training runs during a calibration or a match.

### Queue stage 1: pro blend arm (`pblend-chain.sh`)

- **Arm P-R100I** = `v5.5e-pro` with `rootBlend` 1.0 (turbo preferred 1.0 in H2), the interior prior unchanged (T 1,024,
  blend 0.5). **Control `v5.5e-pro`** (the bar; v5.5e-pro's own margin over `v5.3-pro` is H2's +2.09), calibrated against
  v5.5e-pro's ms.
- Seeds: smoke 106,700,000; screen **106,710,000–299** (level 7); confirmation **106,720,000–799**.

### Queue stage 2: benchmark on the PC (`bench-chain.sh`)

- The yardstick for "outperforms by quite a lot": `docs/BENCHMARK.md`'s break-even level (the level where the lone seat's
  advantage crosses zero, interpolated linearly between two anchors; 95% interval from 2,000 bootstrap replicates
  resampling seeds within each anchor), measured on the PC.
- **Pro:** the best pro after stage 1, and `v5.5e-pro` if different, against levels **7** and **8** on fixed seeds:
  L7 **106,900,000–099**, L8 **106,910,000–099** (100 seeds × 4 rotations each, the benchmark's minimum at high levels;
  4 games at once at L8 for memory). The same fixed block benchmarks every later best pro (stages 3 and 4).
- **Turbo:** `v5.5e-turbo` against levels 6 (**106,920,000–199**, 200 seeds) and 7 (**106,930,000–099**, 100 seeds), so
  the step from turbo to pro is visible.
- Not bracketed (positive at both anchors, or negative at both) is reported as such.

### Queue stage 3: H3a, the network value at interior nodes (`h3a-chain.sh`), pro first

- **Engine** (new, `native.net.interiorValueVisits` n_v, `interiorValueChildren` K = 8): at each interior network call
  (the interior prior's T), the node's first K children in its order before the call are evaluated in the same batch;
  each child's utility for the node's mover (the rank head under the rank reward, as in H1), re-centred on the
  evaluated siblings, enters that edge's Q as n_v virtual visits next to the interior initial value's n0 and the
  child's real visits (`Q = (W + n0·v + n_v·u') / (N + n0 + n_v)`, `u' = clamp(node mean + u − ū)` to the reward's range;
  RAVE's count includes n_v). Not under paranoid search. Off by default.
- **Engineering gates before any game** (stop the queue on failure): the `ort` build and `cargo test --release` in both
  builds pass; identity: n_v 8 with K = 0 plays the control's games exactly (`blokee-match`, development seeds
  106,800,200–201).
- **Pro arms** (control = the best pro after stage 1): **PV8**, **PV32** (n_v 8 and 32, K 8). Seeds: smoke 106,800,000;
  screen **106,820,000–299**; confirmation **106,840,000–799**.
- **Turbo arms** (second; control `v5.5e-turbo`): **TV8**, **TV32** = v5.5e-turbo plus interior calls at T = 512 (H2's
  turbo T) with interior prior blend 0 (only the value is added; H2's turbo interior prior did not beat R100) and n_v 8 /
  32. Seeds: smoke 106,800,100; screen **106,810,000–299**; confirmation **106,830,000–799**.
- **Asynchronous batching and multithreading (H3b) are not in this queue:** they need a parallel search, an evaluation
  queue and WU-UCT accounting, none of which exists; `docs/HYBRID_HANDOFF.md` says what to build. Its pro motivation:
  T = 512 measured 43.6 calls per move, above the synchronous budget, so a lower T needs batching.

### Queue stage 4: H4, expert iteration aimed at pro (`h4-chain.sh`)

- **Budget: at most 5 days of PC time** (projected ≈ 3 days; the summary states the hours used).
- **Generations 1–3.** Self-play with the current network: 6,000 games of `v5.5e-turbo` (16 threads; seeds from
  107,000,000 + 100,000·g) and 1,200 games of the best pro (10 threads, eager trees; seeds from 107,050,000 + 100,000·g),
  record format v3. Retraining: warm start from the previous checkpoint (generation 1 from `h1-A.pt`), 15,000 steps, H1's
  losses and validation rule, data = H1's caches plus every generation's self-play so far, whose **root visits train
  head 1, the head the search uses** (pro-aimed choice: the prior imitates the stronger expert; Pentobi's moves stay in
  that head's data). Export each generation's network.
- **Scoring afterwards** (no per-generation gate): each generation's network inside the best pro config (same
  `iterationScale`: the network's cost is unchanged), **G1, G2, G3**, against that config, 300 seeds **107,500,000–299** at
  level 7; the best cleared generation is confirmed on **107,510,000–799**; a pass becomes the best pro and is benchmarked
  (stage 2's fixed L7/L8 block, which also anchors it to `v5.5e-pro`; `v5.3-pro` is anchored through H2).

### Queue stage 5: H5b (stops for session work)

Not automated: its stub (`h5b-chain.sh`) stops the queue. It needs its own prereg and the engine's mix settings and Auto
calibration (`docs/HYBRID_HANDOFF.md`).

**Seed blocks of the queue:** 106,700,000, 106,710,000–299, 106,720,000–799, 106,800,000, 106,800,100, 106,800,200–201,
106,810,000–299, 106,820,000–299, 106,830,000–799, 106,840,000–799, 106,900,000–099, 106,910,000–099, 106,920,000–199,
106,930,000–099, 107,100,000–105,999, 107,150,000–151,199, 107,200,000–205,999, 107,250,000–251,199, 107,300,000–305,999,
107,350,000–351,199, 107,500,000–299, 107,510,000–799 (all fresh; H2b uses 106,000,000–106,600,799).

## H2c: the root-prior arm at nano and lite, secant calibration (in force; written 2026-11-30 before any H2c game)

Approved by Paul on 2026-11-30 ("Let's do the nano's root-prior arm and lite as well"). In H2b, nano's R100 arm was not
run: its calibration ended at ratio 1.087 after the preregistered 6 rounds of H2b's rule (multiply the scale by control
ms / arm ms), which under-corrects when one network call is about a third of the move; the arm needs about 35
iterations, so it is not infeasible. H2c runs R100 at nano and at lite with a calibration rule that converges. It runs
right after H2b and before the queue's pro stages (`engine-rs/scripts/h2c-chain.sh`, queue stage "h2c").

- **Arms:** **N-R100** (`v5.3-nano` + the network as a root prior, `rootBlend` 1.0, teacher head, temperature 1; the
  committed `engine-rs/models/v5.5e-net.fp32.onnx`) against `v5.3-nano` at Pentobi level 1; **L-R100** (the same on
  `v5.3-lite`) against `v5.3-lite` at level 3. L-R100 runs whatever H2b's lite step found; if H2b also runs an L-R100,
  this is a second, independent block on new seeds (with its own calibration), reported separately and not pooled.
- **Backend** by measurement as in H2b (CUDA vs the CPU provider on one thread, at the control's scale; lower arm ms).
- **Calibration** (development step; idle PC, one thread, 600 recorded positions as H2b, `h2c_calibrate.py`): at most
  **10 rounds**; round 0 at the control's scale, round 1 at scale / ratio, then the secant through the last two (scale,
  ratio) points toward ratio 1, replaced by the bracket's midpoint whenever it falls outside the bracket (largest scale
  with ratio < 1, smallest with ratio > 1); scales stay at or above one iteration. Done when the ratio is in
  **0.97–1.03**; **infeasible** if still above 1.03 at one iteration; **not converged** after 10 rounds (the arm is then
  not run; both reported).
- **Screen / confirmation / rule** as H2: smoke games on development seeds (nano 107,600,000, lite 107,600,100), screens
  of **300 seeds** × 4 rotations, nano **107,610,000–299** (level 1), lite **107,620,000–299** (level 3); a clearing arm is
  confirmed automatically on **800 fresh seeds**, nano **107,630,000–799**, lite **107,640,000–799**; pass = paired lower
  bound above 0 and first-place upper bound ≥ 0; a pass is a candidate for Paul to name. 12 games at once.
- **Seed blocks:** 107,600,000, 107,600,100, 107,610,000–299, 107,620,000–299, 107,630,000–799, 107,640,000–799 (fresh:
  no use of 107,600,000+ in the prereg files, the tracker, the benchmark doc or the scripts on 2026-11-30).
- Time: about 1 h, plus about 1 h per confirmation.


## Sparring benchmark validation (in force; written 2026-11-30 before any sparring game)

Approved by Paul on 2026-11-30. Question: can a fast "sparring" field of Blokee opponents replace Pentobi in screens
(Pentobi then kept for confirmations and the L7/L8 benchmark)? Screens spend most of their time in the three Pentobi
seats. Runs beside the queue on spare capacity (`engine-rs/scripts/sparring-chain.sh`, tmux `spar`, not a queue stage):
at most 4 threads (3 for pro configs), and a run starts only while at least 6 GB are available; results do not depend
on load (fixed iterations).

- **Fields:** **S-NO**, three seats of `N-NO` (`tmp/h2b/configs/N-NO.json`: network-only, CUDA); **S-T**, three seats of
  `v5.5e-turbo`. The tested config is the lone seat (`blokee-match`: the challenger rotates through the four seats; it
  already supports one challenger against three copies of a fixed config, so no engine change and no new identity test).
- **Arms** (every arm with a Pentobi paired difference; Pentobi Δ = its **screen**'s paired difference, 300 seeds), each
  paired against its own tier's control in the same field on the same seeds and seats: H2 T-R50, T-R100, T-RI (control
  `v5.3-turbo`); H2 P-R50, P-RI (`v5.3-pro`, eager); H2b N-NO and H2c N-R100 (`v5.3-nano`); H2b L-R100, L-NO and H2c
  L-R100 (`v5.3-lite`); H2b B-R100, B-RI (`v5.3`); and pblend P-R100I (`v5.5e-pro`), added once its Pentobi screen is
  read. 13 arms, 6 controls.
- **Seeds:** 100 seeds × 4 rotations per config, one fresh block per tier, shared by the tier's arms and its control,
  the same in both fields: turbo **107,700,000–099**, pro **107,710,000–099**, nano **107,720,000–099**, lite
  **107,730,000–099**, base **107,740,000–099**, pblend **107,750,000–099** (no use of 107,700,000+ found on 2026-11-30).
- **Statistic:** the paired difference arm − control (per seed, mean over its rotations; mean over seeds; 95% bootstrap
  over seeds, 2,000 resamples, seed 0), `sparring_report.py`.
- **Criterion, per field** (a field that fails is not used): Spearman rank correlation of Pentobi Δ vs sparring Δ across
  the arms **≥ 0.7**; **and** the sign matches on every arm whose Pentobi 95% interval excludes 0; **and** arms sharing a
  control are ordered the same as by Pentobi (for example the pro arms, P-R50 < P-RI). Reported separately for S-NO and S-T.
- **Throughput:** games per hour per thread (overall and per tier) and peak memory per process, per field.
- Results: `tmp/spar/report.md` and `.json`; committed locally on the PC, not pushed (the coordinator pushes).

## Mac night runs M1 and M2 (in force; written 2026-11-30 22:35 CT, before any M1 or M2 game)

Approved by Paul on 2026-11-30 ("Yes, start both on the Mac"). They run on the Mac (Apple M4 Pro, 10 performance cores,
48 GB) while the PC runs the queue, so as to finish by about 08:00 CT on 2026-12-01. **The network runs on the Mac's CPU**
(ONNX Runtime 1.31.1, CPU provider, `"device": "cpu"`, one intra-op thread), since the Mac has no CUDA. The CPU provider
passed H1's parity check on the PC; moves can still differ from CUDA in rare near-ties, so Mac results are reported as
Mac runs and are not pooled with PC games. Pentobi 31.0 (the same version as the PC), book on, one process per seat.
Script: `engine-rs/scripts/mac-night-chain.sh`; raw output in `tmp/mac/` on the Mac.

### M1: the screen of the canvas's experiment 1 (interior blend 1.0 at pro)

- **Arm P-IB100** = `v5.5e-pro` with `interiorBlend` 1.0 (the network's softmax replaces the interior prior at nodes
  that reach 1,024 visits; root blend 0.5, everything else unchanged). **Control `v5.5e-pro`**. Both on the Mac's CPU.
- **Equal time:** `hq_tools.py calibrate` on the Mac (idle, one thread, 150 recorded positions, band 0.97–1.03 of the
  control's ms). The blend changes no network-call count, so a first-round ratio inside the band is expected.
- **Screen:** smoke 108,000,000 (1 seed, not a result); **300 seeds 108,010,000–299** × 4 rotations against Pentobi
  level 7, paired with the control on the same seeds and seats, 10 games at once. The arm **clears** if the paired
  difference's 95% bootstrap lower bound (2,000 seed resamples) is above 0.
- **Confirmation:** not on the Mac. A cleared arm is confirmed on the PC (CUDA) on **800 fresh seeds 108,020,000–799**
  under the H2 rule (paired lower bound > 0 and first-place upper bound ≥ 0), with the best pro at that time as control.
  If the best pro is then P-R100I (stage 1), P-IB100 is rebased onto it (interiorBlend 1.0 on P-R100I) and re-calibrated
  on the idle PC first. A cleared or null screen is reported as such; a pass is a candidate only, Paul names versions.

### M2: the `v5.5e-turbo` half of queue stage 2 (the benchmark)

- `v5.5e-turbo` (device set to cpu, one thread; nothing else changed) against Pentobi levels **6** (106,920,000–199,
  200 seeds) and **7** (106,930,000–099, 100 seeds), × 4 rotations, the seeds stage 2 fixed; 12 games at once at L6,
  10 at L7. Break-even level and interval as in `docs/BENCHMARK.md`. Reported as the Mac run of the turbo benchmark. The
  PC's stage 2 then benchmarks pro only, unless Paul asks for the turbo half on the PC as well.

**Seed blocks:** 108,000,000, 108,010,000–299, 108,020,000–799 (fresh: no use of 108,000,000+ in the prereg files, the
scripts or the benchmark doc on 2026-11-30); M2 reuses stage 2's fixed blocks by design. Reserved for the Mac:
108,000,000–108,099,999.

## Mac benchmark M3: break-even levels of the nano, lite and base candidates (in force; written 2026-12-01, before any M3 game)

Approved by Paul on 2026-12-01 ("Yes, run the benchmark on the Mac"). `docs/BENCHMARK.md`'s break-even level for the
three confirmed lower-tier candidates, which have no name yet (Paul names them): **N-R100** (H2c nano), **L-R100**
(H2c lite; the same iteration count as H2b's L-R100) and **B-RI** (H2b base). Their configs are copied unchanged from
the PC's `tmp/h2c/configs/` and `tmp/h2b/configs/`, except that the evaluator runs on the Mac's CPU (`"device": "cpu"`,
one intra-op thread). The setup is the same as M1/M2 (ONNX Runtime 1.31.1, Pentobi 31.0, book on, one process per seat).
Script: `engine-rs/scripts/mac-bench-m3.sh`; raw output in `tmp/bench/<name>/` on the Mac.

- **Anchors:** nano levels 3, 4 and 5; lite levels 4, 5 and 6; base levels 5, 6 and 7. If the advantage is still
  positive at the highest anchor, the next level up is added; if it is negative at the lowest, the next level down. This
  repeats until the score is bracketed or level 1 or 9 is reached.
- **Seeds:** 200 per anchor, and 100 at levels 6 and above (`docs/BENCHMARK.md`). Each level uses seed-base + 10,000 ×
  level, with seed-bases nano **108,200,000**, lite **108,300,000** and base **108,400,000**. 10 games at once. The
  score and its interval are as in `docs/BENCHMARK.md`, read with `v53_report.py`.
- **Timing check (descriptive, not a gate):** one seed (108,090,000; 4 games) per candidate and per v5.3 control at the
  tier's own level, one game at a time on the idle Mac. Report ms/move on own moves 5+, against the tier's Pentobi
  ms/move in `docs/BENCHMARK.md`.
- **Seed blocks:** 108,090,000 and 108,200,000–108,490,099. Fresh: no use of 108,100,000+ in the prereg files, the
  scripts or the benchmark doc, on the Mac or the PC, on 2026-12-01. Reserved for the Mac: 108,000,000–108,499,999.

## Mac screen M4: three pro arms against one shared v5.5e-pro control (in force; written 2026-12-01 14:00 CT, before any M4 game)

Approved by Paul on 2026-12-01 ("Let's run the one multi-arm pro screen"). It runs on the Mac with the network on the CPU
provider, as in M1–M3 (ONNX Runtime 1.31.1, one intra-op thread, Pentobi 31.0, book on, one process per seat). Script:
`engine-rs/scripts/mac-m4-chain.sh`; raw output in `tmp/mac-m4/` on the Mac. Mac results are not pooled with PC games.

- **Control:** `v5.5e-pro` (device cpu).
- **Arms**, each `v5.5e-pro` with one change:
  - **P-RIB:** `rootBlend` 1.0 *and* `interiorBlend` 1.0. These are the two changes that each came out positive
    without clearing (pblend P-R100I +0.83 [−0.04, +1.65] on the PC; M1 P-IB100 +0.60 [−0.18, +1.38] on the Mac).
  - **P-T512:** `interiorVisits` 512 instead of 1,024, so more interior nodes get a network call.
  - **P-OPEN:** the canvas's experiment 2. New option `native.net.networkOpeningMaxOwnMove` = 3: on own moves 0–2 the
    network's top legal move (teacher head, one call) replaces the opening shortcut; later moves are unchanged.
    Identity check, done on 2026-12-01 at 13:50: with the option at 0 the engine plays the control's games move for move
    (seed 108,590,000, 4 games vs L1), and with 3 the first own moves change. The cargo tests pass.
- **Equal time:** P-RIB and P-T512 are calibrated with `hq_tools.py calibrate` on the idle Mac (one thread, 150 recorded
  positions, own moves 3+, band 0.97–1.03, at most 6 rounds; an arm that does not converge is not run). P-OPEN keeps
  the control's `iterationScale`: it changes only own moves 0–2, which the calibration positions do not contain. Its
  opening cost (one network call instead of the shortcut) is reported descriptively, as whole-game time per seat.
- **Screen:** smoke games at 108,500,000 (1 seed per arm, not results); **300 seeds 108,510,000–299** × 4 rotations
  against Pentobi level 7, all four configs on the same seeds and seats, 10 games at once. An arm **clears** if its
  paired difference against the control has a 95% bootstrap lower bound (2,000 seed resamples) above 0. There is no
  multiplicity correction, as in H2's multi-arm screens; this is said in the read-out. Of the cleared arms, the one
  with the largest point estimate is selected.
- **Confirmation** of the selected arm on **800 fresh seeds 108,520,000–799** against the control, with the H2 rule:
  paired lower bound > 0 and first-place upper bound ≥ 0. It starts on the Mac automatically after the screen and is
  stopped at **07:00 CT on 2026-12-02** (Paul's window for the Mac). It is resumable and finished later, on the Mac or
  on the PC (CUDA, with a fresh idle calibration), as Paul decides. It is read only when all 800 seeds are complete.
  A pass is a candidate; Paul names versions.
- **Seed blocks:** 108,500,000, 108,510,000–299, 108,520,000–799, and 108,590,000 (identity). Fresh: no use of
  108,500,000+ in the prereg files, the scripts or the benchmark doc on 2026-12-01. They lie in the Mac's reserved
  block, which now extends to 108,000,000–108,599,999.

## Mac screen M5: H4's networks at turbo and base (in force; written 2026-12-02 15:00 CT, before any M5 game)

Approved by Paul on 2026-12-02 ("we can run M5"). It runs on the Mac with the network on the CPU provider, as in M1–M4
(ONNX Runtime 1.31.1, one intra-op thread, Pentobi 31.0, book on, one process per seat). Script:
`engine-rs/scripts/mac-m5-chain.sh`; raw output in `tmp/mac-m5/` on the Mac. It is separate from H4, which scores the
same networks at pro on the PC; M5 changes nothing in H4.

- **Networks:** H4's generation networks, copied from the PC's `tmp/h4/onnx/` (fp32, `resnet3-b8w96`, the same
  architecture and size as `v5.5e-net`), SHA-256 G1 `9832b94c…d490e`, G2 `ceefd7e3…477fc`, G3 `c16ad5b5…c0379`
  (full hashes in the script, checked before any game).
- **Arms:** at each tier, the tier's config with only `native.net.evaluator.model` replaced (**G1, G2, G3**). Head,
  blends, `interiorVisits` and `iterationScale` are unchanged. Equal time holds by construction (same network cost
  per call, same search), the rule H4 uses at pro; no calibration is run.
- **Turbo:** control `v5.5e-turbo` (device cpu). Screen **300 seeds 108,540,000–299** × 4 rotations against Pentobi
  level 6, 12 games at once.
- **Base:** control `v5.5e` (device cpu). Screen **300 seeds 108,550,000–299** × 4 rotations against Pentobi level 5,
  12 games at once.
- **Smoke:** 1 seed (108,530,000) per arm and tier, not results.
- **Rule (each tier separately):** an arm **clears** if its paired difference against the tier's control has a 95%
  bootstrap lower bound (2,000 seed resamples) above 0. No multiplicity correction (three arms per tier, as in H2's
  multi-arm screens); this is said in the read-out. Of the cleared arms, the one with the largest point estimate is
  selected and confirmed on the Mac on **800 fresh seeds** (turbo **108,560,000–799** at L6, base **108,570,000–799**
  at L5), pass = paired lower bound > 0 and first-place upper bound ≥ 0. A pass is a candidate for that tier; Paul
  names versions. Nulls are reported as nulls.
- **Seed blocks:** 108,530,000, 108,540,000–299, 108,550,000–299, 108,560,000–799, 108,570,000–799. Fresh: no use of
  108,530,000–108,579,999 in the prereg files, the scripts or the benchmark doc on 2026-12-02. They lie in the Mac's
  reserved block 108,000,000–108,599,999.

## Mac M6: H4's generation-1 recipe with pro-matched expert targets (in force; written 2026-12-02 23:00 CT, before training or any M6 game)

Approved by Paul on 2026-12-02 ("run item 4"; canvas `hybrid-pro-next-experiments`, item 4). Script
`engine-rs/scripts/mac-m6-chain.sh`; raw output in `tmp/mac-m6/` on the Mac. It changes nothing in H4.

- **Question:** H4's expert targets (root visits → head 1, the head the search uses) came 83% from `v5.5e-turbo`
  self-play and 17% from pro self-play, because the merged cache is sampled by records. Do pro-weighted targets give
  a network that plays better inside the pro search?
- **Arm GM (training):** exactly G1's recipe (`train_v3.py`, warm start from `h1-A.pt`, 15,000 steps, batch 512,
  lr 1e-3, EMA 0.999, no AMP, H1's selfplay caches `turbo`/`pro` and teacher caches `L7`/`L8`, same loss weights,
  same validation rule), except that the generation-1 expert data is given as two caches built separately from the
  same games (`tmp/h4/gen1/sp-turbo`, 433,019 records, and `sp-pro`, 86,897; together H4's `cache-1`, 519,916) and
  the new flag `--expert-equal` keeps their total batch share (0.183, as in G1) but splits it equally (0.091 each).
  Teacher share, selfplay share, total updates and old data (none) are unchanged. **Deviation from the canvas:**
  value, ownership and utility targets ride on the same rows, so value sampling also shifts toward pro games; it
  cannot be held fixed without a separate sampler. Pro expert records are drawn about 5x as often as in G1, so some
  over-fitting to the 960 training games is possible; the held-out losses below show it.
- **Where:** training on the Mac's GPU (MPS, torch 2.14.1; dry run 736 ms/step, so about 3.5 h); G1 was trained on the
  PC's CUDA, so GM vs G1 also differs by device and nondeterminism. ONNX export on the PC with H4's exporter.
- **Held-out losses (descriptive):** h1-A, G1 and GM on the test games (split 2, never trained on) of the L7 teacher
  cache (head-1 CE on Pentobi's move) and of the generation-1 pro and turbo expert caches (head-1 CE on root visits).
- **Screen:** control `v5.5e-pro` (device cpu); arms **G1** (H4's network, SHA-256 `9832b94c…d490e`) and **GM**, each
  the control with only the model file replaced (same architecture, same `iterationScale`; equal time by
  construction, H4's rule). Smoke 108,580,000 (1 seed per arm, not results); **300 seeds 108,581,000–299** × 4
  rotations against Pentobi level 7, 10 games at once. The control's and G1's games may be played while GM trains.
  An arm **clears** if its paired lower bound (2,000 seed resamples) is above 0; no multiplicity correction (two
  arms); of the cleared arms, the larger point estimate is selected. GM − G1 on the same seeds is reported
  descriptively.
- **Confirmation** of the selected arm on **800 fresh seeds 108,582,000–799** on the Mac, pass = paired lower bound > 0
  and first-place upper bound ≥ 0. A pass is a pro candidate; Paul names versions. Nulls are reported as nulls.
- **Seed blocks:** 108,580,000, 108,581,000–299, 108,582,000–799. Fresh: no use of 108,580,000–108,589,999 in the prereg
  files, the scripts or the benchmark doc, on the Mac or the PC, on 2026-12-02. Inside the Mac's reserved block.

