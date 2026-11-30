# blokee — native engine

A Rust port of the bitboard engine (`src/ai/bitboard/`) for offline work: matches, tuning and
self-play data. The TS engine remains the reference and the browser engine for the bitboard
versions; this crate's first contract is to make **exactly** the decisions the TS engine makes, so
native workers drop into the existing harness without changing any number it reports. The v5
models, which only this engine can play, reach the browser as this crate compiled to WebAssembly
(see [WebAssembly build](#webassembly-build-the-v5-models-in-the-browser)).

## What is ported

| TS | Rust |
|---|---|
| `src/ai/rng.ts` | `rng.rs` — mulberry32, same stream |
| `bitboard.ts`, `placements.ts`, `zobrist.ts`, `seats.ts`, `position.ts` | `bitboard.rs`, `placements.rs`, `position.rs` |
| `territory.ts`, `regions.ts`, `features.ts` | `territory.rs`, `regions.rs`, `features.rs` |
| `ordering.ts`, `backup.ts` | `ordering.rs`, `backup.rs` |
| `playout.ts`, `rolloutPolicy.ts` | `playout.rs`, `rollout_policy.rs` |
| `packer.ts` | `packer.rs` |
| `mcts.ts` (`V12Search`) | `search.rs` |
| `index.ts` (`searchBestMoveV12`, `rankMovesGreedyV12`), `openingSelect.ts` (heuristic) | `engine.rs` |
| `src/ai/selfplay.ts` (`playSeatedGame`) | `game.rs` |
| `scripts/tournamentWorker.ts` | `bin/blokee-worker.rs` |

Not ported, and **rejected** rather than ignored when a config asks for them
(`BitboardParams::unsupported`): learned leaf/prior networks from TS (`netPath`, `pooledNetPath`),
opening books, `treeReuse`, root ensembles, root audits, piece feasibility, iteration banking, root
grouping, sequential halving, RAVE, variance tuning, MAST and implicit max^n. 119 of the 196
registered bitboard versions use none of these — including every release and champion (v3.1, v3.2,
v3.5, v3.7, the v4.1 family); `cargo run --release --example support_report` lists the rest.

Stays in TS: the UI and browser worker, the legacy object engine (`src/engine`, `src/ai/mcts.ts`),
the version registry, and the harness's orchestration and statistics.

## Exactness

`cargo test --release` checks fixtures written by `scripts/dumpGoldens.ts` (regenerate with
`npm run native:goldens`) bit-for-bit: tables and hashes, the RNG stream, legal moves, territory,
E_i, ordering, the greedy ranker, playouts, full searches and whole seeded games. Floats are
compared with `==`.

Two V8 behaviours are reproduced explicitly in `jsmath.rs`: `Math.exp` is V8's fdlibm port **as
clang compiles it on arm64** (the polynomial is FMA-contracted), and `Math.pow` is the platform's
libm. Parity therefore holds between the two engines on the same machine, which is the same
guarantee the TS engine already gives across processes.

## Speed (M4 Pro)

| | TS | native |
|---|---:|---:|
| µs / iteration, `v4.1-ultra` params, opening / midgame / late | 145 / 125 / 94 | 24.6 / 22.0 / 17.2 |
| `v4.1-ultra` mirror, 8 games at base 300, CPU seconds | 191 | 34 |
| `v4.1-ultra` self-play at base 300, games per hour | ≈780 (8 workers) | ≈8,800 (11 threads) |

The two changes that mattered beyond the port itself, both decision-identical:

- the rollout's legality test runs on an 11×11 window around the drawn corner, packed into a u128,
  against a few hundred translation-invariant shapes instead of 13-word board masks;
- the territory BFS expands whole layers as 7×u64 bitboards.

S4 (2026-11-13, `research_paper/v5_speed_and_prior_refit_results.md`), also decision-identical
(every search's ranked output bit for bit, games move for move against the previous binary;
`tests/s4.rs` checks the two rewritten kernels against their reference versions):

- the fitted prior's scorer adds a per-band, per-placement static prefix (features 0–22) and visits
  only the board words a placement touches (`PriorModel::score`; `score_reference` is the old one);
- `sort_by_score` sorts packed integer keys (same permutation as the stable comparator sort);
- `shift_into`'s column masks are built once instead of on every shift;
- selection skips untouched edges once a bound on all of them is below the best score, and scores
  untouched edges from stored per-edge factors (`1.0·cPuct·p`, `sqrt(p/p_max)`) with the same bits;
- the leaf's endgame gate computes only each seat's reach (`compute_reach`), not the full
  territory map;
- the rollout draws its first corner as the n-th set bit without listing every corner, and the
  cover-list scans (rollout and move generation) iterate the pieces in hand by bit.

## Binaries

```bash
cargo build --release --manifest-path engine-rs/Cargo.toml     # npm run native:build

# Harness workers: any script built on scripts/lib/pool.ts.
npm run match -- --native --challenger v4.1-ultra --champion v3.5 --iterations 300 --seeds 100
BLOKEE_NATIVE=1 npm run matrix -- ...

# Native-only matches (configs with `native` extensions), scored by the TS statistic.
engine-rs/target/release/blokee-match --challenger a.json --champion engine-rs/configs/v4.1-ultra.json \
  --seeds 100 --seed-base 72345678 --budget 300 --out selfplay-results/m.jsonl
npm run aggregate -- selfplay-results/m.jsonl

# Self-play training data (512-byte records; layout in <out>/meta.json, reader in ml/torch/records.py).
engine-rs/target/release/blokee-selfplay --config engine-rs/configs/v4.1-ultra.json \
  --games 20000 --budget 300 --threads 11 --seed-base 61000000 --out ml/data/selfplay-v41u-300

# Hybrid H1: record format v3 (every legal move with its real root visits and prior, root values for all
# four seats, final scores; layout in src/record_v3.rs and <out>/meta.json, reader ml/torch/records_v3.py).
engine-rs/target/release/blokee-selfplay --config engine-rs/configs/v5.3-turbo.json --format v3 \
  --games 20000 --budget 300 --threads 16 --seed-base 105100000 --out tmp/h1/data/turbo

# Hybrid H1: Pentobi in all four seats from one pentobi-gtp process per game, its moves recorded,
# then converted to v3 records (one-hot on the move played).
engine-rs/target/release/blokee-pentobi --mode pentobi-self --level 7 --rotations 1 --seeds 100 \
  --seed-base 105300000 --threads 16 --label h1-L7 --out tmp/h1/L7.jsonl --moves-out tmp/h1/L7.moves.jsonl
engine-rs/target/release/examples/h1_moves_v3 tmp/h1/data/L7 7 tmp/h1/L7.moves.jsonl

# External benchmark against Pentobi's GTP engine (X1; build and gate in docs/E6_RUNBOOK.md).
engine-rs/target/release/blokee-pentobi --blokee engine-rs/configs/v4.2-ultra.json \
  --pentobi ~/src/pentobi-build/pentobi_gtp/pentobi-gtp --mode one-blokee --level 9 \
  --seeds 100 --seed-base 79000000 --budget 300 --threads 5 --label x1a --out tmp/x1/x1a.jsonl

# Placement geometry for the Python trainers.
engine-rs/target/release/blokee-tables > ml/data/placements.json
```

## WebAssembly build (the v5 models in the browser)

The v5 configs carry `native` blocks the TS engine cannot play, so the app runs them on this crate
compiled to `wasm32-unknown-unknown`. `engine-wasm/` is a small separate crate that depends on this
one and exposes only what the app needs: create an engine from a config JSON (plus the rollout
table's JSON), and search a position for a seat with a seed and a base budget, returning the
ranked root moves (`mv`, `visits`, `value`, as `Engine::search` returns them). The interface is
seven plain `extern "C"` exports (allocate/free a buffer, create/free an engine, search, read the
result) with JSON through linear memory; the module imports nothing, so there is no wasm-bindgen
CLI to keep in step with the crate.

```bash
rustup target add wasm32-unknown-unknown
npm run wasm:build    # → src/ai/nativeWasm/blokee_engine.wasm (committed; ~0.7 MB, 0.25 MB gzipped)
npm run wasm:check -- --moves tmp/d1/x1-l6a.moves.jsonl   # native vs WASM on recorded positions
```

The `.wasm` is committed so `npm run build` needs no Rust toolchain; rebuild it with
`npm run wasm:build` after any change to `engine-rs/src` or `engine-wasm/src`.

**Gated out of the wasm32 build** (`cfg(not(target_arch = "wasm32"))`; native code unchanged):

- `native.prior` and `native.net` (Unix-socket clients in `prior.rs`, `net.rs`): the clients become
  stubs whose `connect` fails, so `Engine::new` refuses such a config, and `engine-wasm` refuses it
  first with "config asks for native.prior … which the WASM build cannot run".
- `gtp.rs` (the Pentobi bridge; child processes) is not compiled.
- `game.rs` does not read `Instant` (it panics on wasm32) and reports 0 seconds per seat.
- Rollout tables are passed in as JSON text; `RolloutPolicy::from_file` is never reached.

**Native behaviour is unchanged.** Against the binaries built before the gating: `cargo test
--release` passes; `examples/s4_identity` (12 recorded positions × v5.2-nano, v5.2, v5.0-ultra),
`blokee-selfplay` (4 v5.2-lite games: `shard-00.bin`, `games.jsonl`) and `blokee-match` on three
seeds (v5.2 vs v5.2-lite and v5.0-ultra vs v5.2-nano, 24 games, the timing field aside) are
byte-identical.

**Same decisions as native** (`scripts/nativeWasmCheck.ts`, 2026-11-16): the same requests go to
the `.wasm` under node and to `engine-wasm`'s native twin (`blokee-wasm-probe`, the same request
code linked natively), on midgame positions from `tmp/d1/x1-l6a.moves.jsonl` (plies 16–60, fixed
seeds, base budget 300), 20 per config, plus 16 opening positions (ply 12) for v5.2-pro.

| Config | Positions | Same best move | Every root move's visits identical | Response bit-identical |
|---|---:|---:|---:|---:|
| v5.2-nano | 20 | 20 | 20 | 9 |
| v5.2-lite | 20 | 20 | 20 | 7 |
| v5.2 | 20 | 20 | 20 | 4 |
| v5.0-ultra | 20 | 20 | 20 | 3 |
| v5.2-pro | 20 + 16 | 36 | 36 | 3 |

Every search made the same decision with the same visit counts and iterations. What differs is the
reported `value` of some moves in the last bits (largest difference 2.9e-12 squares). The cause is
the math library: wasm32 has no libm, so `f64::tanh`, `ln`, `powf` and `exp` are Rust's port of
musl's, while native macOS calls Apple's. On 200,000–400,000 inputs each, the two disagree by one
ulp on 20% of `tanh` calls (the rank reward), 8% of `pow` (the corner exponent), 9.5% of `exp`, and
1% of `ln` on integers (priorLog's `ln(N + 1)`); `fma` and `sqrt` agree everywhere, so `jsmath::exp`
(V8's fdlibm port) is identical. Apple's functions are not correctly rounded either (against
200-bit references: tanh wrong on 0.6% of inputs, pow 0.24%), so no portable implementation can
match native to the bit. A decision changes only if a selection comparison falls within those last
bits, which did not happen in 116 searches. The WASM results are the same in every browser and on
every OS (wasm float semantics are deterministic), whereas native results already depend on the
platform's libm.

**In the app** (`src/ai/nativeWasm/`): versions with `engine: 'native-wasm'` carry their config
(imported from `engine-rs/configs/*.json`) in `AlgoConfig.native`; `searchBestMove` hands them to
the module inside the AI worker, never on the page's main thread. The UI's base budget (300) is
passed unscaled and the engine applies the config's `iterationScale` once, as `blokee-match
--budget 300` does. Registered: `v5.0-ultra`, `v5.2-nano`, `v5.2-lite`, `v5.2`, `v5.2-pro`;
`v5.2-ultra` is not (about 10 GB at native speed; wasm32 stops at 4 GB).

**Speed** (2026-11-16, M4 Pro shared with other runs, load average 40–65; 20 midgame positions,
plies 16–60; each WASM search alternated with the native one on the same position; ms per move):

| Tier | Native | WASM, node | WASM, Chromium (app worker) | Chromium ÷ native | Node ÷ native |
|---|---:|---:|---:|---:|---:|
| v5.2-nano | 1.6 | 3.3 | 3.8 | 3.0 | 1.6 |
| v5.2-lite | 3.3 | 5.1 | 3.9 | 1.7 | 1.5 |
| v5.2 | 10.0 | 14.6 | 12.3 | 1.2 | 1.6 |
| v5.0-ultra | 40.2 | 45.9 | 39.8 | 1.15 | 1.5 |
| v5.2-pro | 508 | 671 | 583 | 1.13 | 1.3 |

Medians; ratios are medians of per-position ratios (`scripts/nativeWasmBrowserBench.ts`,
`scripts/nativeWasmCheck.ts`). The Chromium time is the app's whole `suggestMove` round trip, so
the small tiers mostly measure its fixed 2–3 ms of messaging and move tip. Early searched moves
cost more: on the first searched move (ply 12) v5.2-pro took 2.9 s native and 4.5 s under node
(median of 16).

**Memory**: linear memory only grows, so its size after a search is that search's peak (or an
earlier one's). v5.2-pro reached 381 MB over the 20 midgame positions and 581 MB on the first
searched move (16 positions at ply 12, up to 832 root moves); natively the same searches peak at
414 MB and 722 MB (`/usr/bin/time -l`, peak footprint). The other tiers stay under 50 MB.

`engine-rs/configs/` holds every bitboard version resolved by the TS registry
(`scripts/exportResolvedConfigs.ts`). Regenerate it whenever a version changes; never edit it.

## Native-only extensions

A config may carry a `native` block that the TS engine never sees, so such a config can only be
played natively:

```json
"native": { "prior": { "socket": "/tmp/blokee-prior.sock", "blend": 0.5, "temperature": 1.0,
                       "phase": "all", "pseudoVisits": 0 } }
```

`prior` blends a learned policy, served by `ml/torch/serve.py`, into the root PUCT prior with the
semantics of TS `netPrior`/`netPriorBlend`/`rootPriorPseudoVisits`.

`net` (experiment E6; a config carries `prior` or `net`, never both) puts a model-v2 network,
served by `ml/torch/serve.py --protocol 2`, inside the search as a second evaluator. Every rollout
is kept:

```json
"native": { "net": { "socket": "/tmp/blokee-e6.sock", "rootBlend": 0.5, "temperature": 1.0,
                     "depth1Blend": 0.0, "depth1Temperature": 1.0, "valueVisits": 0.0 } }
```

- One batched call per searched move (`net.rs`, pipelined): the root, and when either child
  channel is on, every non-terminal root child. Roots with fewer than two moves are not sent.
- `rootBlend`/`temperature`: the root prior, with the same arithmetic as `prior` (no re-sort).
  With both child channels at 0 this is exactly `prior` with phase `all` and no pseudo-visits.
- `depth1Blend`: when a root child's node is initialised, the network's policy is blended into its
  prior and its moves are stably re-sorted by the blended prior, so widening opens them in that order.
- `valueVisits` (`n_v`): in root selection only, `Q_i = (W_i + n_v·u'_i) / (N_i + n_v)`, where
  `u_i = (1−β)·margin + β·rank` for the root seat (β the search's rank blend) and
  `u'_i = clamp(root mean + u_i − mean_j u_j, 0, 1)`. Backup, widening and the move choice (by real
  visits) are unchanged.
- `blokee-match` logs the challenger's searched moves, network positions and seconds per game
  (`challengerSearches`, `challengerNetEvals`, `challengerSeconds`) and prints evaluations/move.

**In-process network (hybrid H0, `evaluator.rs`).** `net.evaluator` runs the same network inside the
engine instead of over the socket (`socket` may then be omitted or empty):

```json
"native": { "net": { "evaluator": { "backend": "ort", "model": "ml/data/onnx/resnet2-b8w96-g36k-s0.fp32.onnx",
                                    "device": "cuda", "threads": 0, "tf32": false },
                     "rootBlend": 0.5, "temperature": 1.0, "depth1Blend": 0.0, "valueVisits": 0.0 } }
```

- The model is exported by `ml/torch/onnx_export.py` (fp32 and fp16, protocol 2's outputs); the
  inputs are encoded in Rust by `net_features.rs`, a port of `ml/torch/features.py` that equals it
  element for element (`ml/torch/h0_encoding_parity.py`).
- `device` "cuda", "cpu" or "coreml" (cargo feature `ort-coreml`, not measured yet); `threads` is the
  session's intra-op thread count (0: ONNX Runtime's default); `tf32` the CUDA provider's TF32 (off:
  fp32 stays fp32). Engines in one process with the same options share one session.
- Needs the cargo feature `ort` (`cargo build --release --features ort`, conventionally with
  `CARGO_TARGET_DIR=target-ort`). ONNX Runtime is loaded at run time from `evaluator.library` or
  `ORT_DYLIB_PATH`; on Linux `source engine-rs/scripts/h0-env.sh` points both it and the CUDA
  libraries at the `onnxruntime-gpu` / torch wheels in `ml/.venv-hybrid`. A default build refuses an
  `evaluator` config.
- Without an `evaluator` key nothing changes: the socket client is the same code as before
  (identity record in `research_paper/v5_hybrid_results.md`).

**Network v3 (hybrid H1).** `evaluator.format` "v3" loads a model from `ml/torch/onnx_export_v3.py`:
its policy covers every placement (91 orientations × 400 anchor cells in the mover's frame,
`net_v3.rs` / `ml/torch/policy_index.py`), so it scores any number of moves, including a v5 root that
holds every legal move:

```json
"native": { "candidates": { ... }, "rave": { ... }, "selection": { ... }, "reward": { "kind": "rank", ... },
            "net": { "evaluator": { "backend": "ort", "model": "ml/data/onnx/<name>.fp32.onnx", "device": "cuda",
                                    "format": "v3", "head": "teacher" },
                     "rootBlend": 0.5, "temperature": 1.0 } }
```

- `head` picks the policy output: "teacher" (default; trained on Pentobi's moves) or "policy"
  (trained on the search's root visits). The 12 utilities are the same as protocol 2's.
- The inputs are the board only (`Inputs::push_board`); the logits returned are those of the moves
  asked for, in order (`Evaluator::evaluate_moves`). The socket path has no v3 mode.
- **With the v5 features.** A v3 network may be combined with `native.candidates`, and, when
  `valueVisits` is 0, with `native.rave` and `native.selection` (they only see changed priors). After
  the root prior is blended, the root's largest prior and, with `initVisits`, the value-initialised
  children's ratios `sqrt(p_i / p_max)` are recomputed from the blended prior. `interiorCap.lazy` and
  `interiorCap.adaptive` are refused only with `depth1Blend` > 0. `valueVisits` > 0 is refused with
  `native.candidates.initVisits` > 0 (both would set the root's Q).
- **Interior prior** (`interiorVisits` T, `interiorBlend`, `interiorTemperature`; v3 only, off by
  default). When an interior node's real visits reach T, the search makes one synchronous network
  call for it, blends the network's softmax into the node's prior and stably re-sorts the node's moves
  by the blended prior, carrying each edge's child, visits and AMAF statistics along. The interior
  cap's window (the first floor(a + b·√N) moves in prior order) then holds the best moves by the
  blended prior. Needs `interiorFull` and `interiorNoWidening`; refused with `interiorCap.lazy` or
  `adaptive`. Each call counts as one network evaluation in `blokee-match`'s log.
- **Network-only move** (`networkOnly`, hybrid H2b; v3 only): no tree search; each searched decision is one call over
  every legal move and the highest logit is played (`Source::Network`). The opening shortcut and the packer stay.
- **Interior value** (`interiorValueVisits` n_v, `interiorValueChildren` K = 8; hybrid H3a; v3 with `interiorVisits`):
  each interior call also evaluates the node's first K children; their utilities for the node's mover (rank head under
  the rank reward), re-centred on the evaluated siblings, enter those edges' Q as n_v virtual visits beside the interior
  initial value (`Q = (W + n0·v + n_v·u') / (N + n0 + n_v)`). Not under paranoid search. Off by default.
- **Rank reward.** `native.reward` "rank" is no longer refused with `native.net`. Under rank the
  search's values are in rank units (fraction of opponents beaten, plus zero-mean quality and length
  bonuses in [−1, 1] times their weights), so the value channel's utility is the network's rank head
  alone, `u_i = rank_i`, and only its differences between siblings enter
  (`u'_i = root mean + u_i − mean_j u_j`, clamped to the reward's range [−(q + l), 1 + q + l] instead
  of [0, 1]). With the blend reward the channel is unchanged. Nothing changes without `native.net`.

### Candidate generation (P4/P5, the first v5.0 port)

`candidates` changes which root moves enter the tree, the prior they get, and the value a root child
starts with. Every key is optional; absent (or `{}`) plays exactly as before (parity tests, a 0.00
mirror and byte-identical self-play; `research_paper/v5_p4_p5_candidate_generation_results.md`).

```json
"native": { "candidates": { "rootScorer": "fitted", "rootFull": true, "rootNoWidening": true,
                            "initVisits": 3, "interiorScorer": "ordering", "temperature": 1.0,
                            "model": { "features": [...], "bands": [...] } } }
```

- `rootScorer`: `"ordering"` (default: today's hand ordering) or `"fitted"` (the move-feature prior
  in `model`, `feature_prior.rs`). With `"fitted"` the root no longer goes through today's
  size/centre funnel: every legal move is scored, and the best `rootShortlist` (40) are kept unless
  `rootFull`. Priors are the scorer's softmax over the kept moves, at `temperature` for the fitted
  score and at `priorTemp` for the ordering score.
- `rootFull`: every legal root move becomes a child, sorted best first by the root scorer. With
  `"ordering"` every legal move gets today's ordering score (the split term's budget of 24 goes to
  the moves the size/centre tier ranks highest, as today).
- `rootNoWidening`: no progressive widening at the root. Every root child is selectable from the
  first iteration: an unvisited child is scored with its initial value (below) or, without
  `initVisits`, with the usual first-play value (the root mean minus `fpuReduction`), instead of being
  opened one per iteration in prior order. Interior nodes keep today's widening.
- `initVisits` (`n0`, 0 = off): value-initialised root children. In root selection only,
  `Q_i = (W_i + n0·v_i) / (N_i + n0)` with `v_i = m · sqrt(p_i / p_max)`, `m` the root's current
  rollout mean for the root seat (0.5 before the first visit) and `p` the root prior; an unvisited
  child scores `v_i`. This is the E6 `valueVisits` mixing with a prior-derived value. The virtual
  visits never count towards the move choice (real visits) or backup. **With widening on**, children
  still enter one per iteration on today's schedule (`wideningInit` + `wideningGrowth`·sqrt(N), about
  63 children by 4,800 iterations) and are visited once on entry; `n0` then only shades their Q.
  Pentobi has no widening, so the port's main arms set `rootNoWidening`.
- `interiorScorer`: `"ordering"` (default) or `"fitted"`. With `"fitted"` an interior node keeps
  today's size/centre funnel (`max(2·nodeShortlist, 48)` moves) and today's shortlist size
  (`nodeShortlist`, 24), but the fitted score chooses and orders the shortlist and gives its prior
  (softmax at `temperature`). The local-response features see the game's last placements followed by
  the moves on the tree path.
- `model`: the fitted model, inline (`ml/v5-prior-weights.json`: `features` must equal the engine's
  feature layout, one weight vector per own-move band). Fitted by `ml/p4_fit_prior.py` on features
  dumped by `examples/p4_features.rs`, which calls the same `PriorContext::features` the search does.
- The local-response features (`local_attach`, `local_near`) need the game's last three placements.
  `game::play_game_observed` (blokee-match, blokee-selfplay, blokee-worker) and the Pentobi bridge pass them with
  `Engine::set_recent` before each search; any other caller gets them as zero.
- The opening shortcut (heuristic first three own moves) and the sealed-region packer are unchanged.
- Refused in `unsupported()`: `candidates` together with `prior` or `net` (their records hold at most
  64 root candidates and E6 recomputes root-child shortlists outside the tree), unknown scorer names,
  a fitted scorer without a model, a model whose feature list does not match, negative `initVisits`,
  non-positive `temperature`.
- More than 64 root candidates elsewhere: `blokee-selfplay` keeps the 64 most-visited root children
  of a decision (its record has 64 slots and `ranked` is sorted by visits), so records stay
  well-formed but are truncated; `blokee-match`, the bridge and the worker only read the chosen move.

### Rollout policy and reward (P1–P3)

`rollout` and `reward` change what each simulation plays and what it returns. Absent (or
`{"policy": "sampled"}` / `{"kind": "blend"}`) plays exactly as before (parity tests, a 0.00 mirror;
`research_paper/v5_p1_p3_rollout_results.md`). Both blocks refuse unknown keys.

```json
"native": { "rollout": { "policy": "all", "sizeWeight": 1.3995, "localWeight": 0.7185, "localOwnExtra": 0.6515 },
            "reward":  { "kind": "rank", "qualityWeight": 0.25, "qualitySlope": 1.0, "lengthWeight": 0.1 } }
```

- `rollout.policy`: `"sampled"` (default; today: one random own corner, at most `playoutMoveCap`
  placements, uniform `playoutEps` of the time, else the table policy) or `"all"`: the mover's whole
  legal-move list, sampled with weight `exp(sizeWeight·size + localWeight·(local + localOwnExtra·localOwn))`.
  `playoutEps`, `playoutMoveCap`, `playoutCorners` and the table policy are then unused;
  `playoutCutoff` still applies.
- Local squares (`playout::local_squares`): for each opponent placement made since the mover's own
  last placement (the game's last placements, then the tree path, then the rollout), the corners it
  opened that the opponent can still use, plus their empty orthogonal neighbours not forbidden to
  that opponent. `local` counts the move's squares on that set, `localOwn` those that are also the
  mover's own open corners.
- The legal-move lists are incremental (P2, `move_lists.rs`): generated once per search at the root,
  derived from there the first time a seat moves in a rollout, then updated after every placement.
  `tests/move_lists.rs` checks them against a from-scratch generation at every ply of 7,000 random games.
- `reward.kind`: `"blend"` (default; today: `(1 − β)·sigmoid(margin over the best opponent /
  sigmoidScale) + β·rank`, β = `rankBlend` shifted by the lead) or `"rank"`:
  `v_i = rank_i + qualityWeight·tanh(qualitySlope·z_i) − lengthWeight·(rank_i − ½)·tanh(qualitySlope·z_len)`.
  `rank_i` is the fraction of opponents seat i beats (ties count half); `z_i` is i's score minus the
  mean of the other three, standardised by the running mean and deviation of that quantity over this
  search's simulations (cleared at each search, each sample added before it is standardised); `z_len`
  is the game length in placements standardised the same way. It replaces the value of every finished
  game (rollout end, terminal tree node, all seats sealed; the length term is left out where the
  packer solved a region, as its piece count is unknown). `firstWeight` f (v5.1 R1, default 0 = off,
  in [0, 1], kind `"rank"` only) replaces the leading `rank_i` by `(1 − f)·rank_i + f·first_i`, where
  `first_i` = 1/t if seat i is one of the t seats sharing the highest score and 0 otherwise; that part
  still runs from 0 to 1, so the other constants keep their scale (the length term still uses `rank_i`).
  The truncated-rollout evaluation path
  (never reached at `playoutCutoff` 84) keeps the old value.
- `reward.nextWeight` (round 3 D2, default 0 = off): in the rank term the next seat in turn order
  weighs `nextWeight`, the other two opponents 1 (the rank stays in [0, 1]).
- `candidates.nextPressure` (round 3 D1, default 0 = off): adds `nextPressure · z` to every fitted
  prior score at the root and interior nodes, z the move's pressure on the next seat still in the
  game (sum over its cells of how many of that seat's legal placements cover the cell), standardised
  over the node's candidates.
- `rollout.epsCap` (R2, sampled rollouts only, default 0 = off): the ε-branch is drawn before the
  corner scan, and when it is taken at most `epsCap` placements are collected (instead of
  `playoutMoveCap`) and one is picked uniformly; the policy branch is unchanged. Cheaper rollouts,
  more biased exploration moves.
- Refused in `unsupported()`: unknown policy or kind, non-finite or out-of-range weights,
  `qualitySlope` ≤ 0, `reward` kind `"rank"` with `native.net` (its value channel uses the old
  reward's scale) or with `leafMaterialBlend` > 0.

### RAVE and last-good-reply (P6/P7)

`rave` adds all-moves-as-first statistics to the tree; `lastGoodReply` adds a reply table to the
rollouts. Absent (or `{"weight": 0}` / `{"enabled": false}`) plays exactly as before (parity tests,
a 0.00 mirror, `tests/rave_lgr.rs`; `research_paper/v5_p6_p7_rave_results.md`). Both blocks refuse
unknown keys. Written from the published ideas (Gelly & Silver's RAVE with Silver's minimum-error
schedule; Drake's last-good-reply and Baier & Drake's forgetting); no code or constant from Pentobi.

```json
"native": { "rave": { "weight": 0.5, "equivalence": 100, "distanceDecay": 0.5, "scope": "all" },
            "lastGoodReply": { "enabled": true, "forget": true } }
```

- **Statistics (`search.rs`, `update_amaf`, after `backup`).** Each simulation's placements are
  listed in order, (seat, placement): the tree path, then the rollout. For every path node (the root
  only with `scope` `"root"`), each child edge whose placement the node's mover played at or after
  that node gets `sum += w·v`, `weight += w`, where `v` is the simulation's value for the node's Q
  component (the mover, or the root seat when the search is paranoid) and
  `w = 1 − distanceDecay·k/L` (`k` moves after the node, `L` moves from the node to the end of the
  simulation). The edge actually taken counts with `k = 0`. A placement occupies its cells, so it
  occurs at most once per simulation. The root, which can have hundreds of edges, is matched through
  a placement → edge table; interior nodes (at most `nodeShortlist` edges) by scanning their edges.
- **Selection (`select`).** For an edge with AMAF weight > 0, after Q is formed as before (initial
  value, value-initialised root mix or child mean): `Q ← (1 − β)·Q + β·Q_amaf`,
  `β = ñ / (ñ + n + n·ñ/equivalence)`, `ñ = weight × AMAF weight sum`, `n` = the child's visits plus
  `initVisits` at a value-initialised root (0 for an unvisited interior child, so its AMAF mean
  replaces the first-play value). The exploration and history terms, the final move choice (visits)
  and the early stop are unchanged.
- **Reply table (`reply_table.rs`, `playout.rs`).** Per seat, previous placement → reply. After a
  simulation that ends in a known final score (rollout to the end, terminal node, all seats sealed),
  every placement in it (tree and rollout) is stored as the reply of its seat to the placement just
  before it (the game's last placement before the root for the first one) if that seat's score is
  the highest (ties included); with `forget`, a stored reply equal to a non-winner's is deleted. In a
  rollout, the stored reply to the previous placement is played whenever it is legal, before the
  ε-random draw, the corner sampling and the table policy (`"sampled"`) or the weighted draw
  (`"all"`). Cleared at the start of every search. The progressive-history term (`historyWeight`)
  is untouched: it acts in tree selection and still learns from every backed-up edge.
- Refused in `unsupported()`: negative or non-finite `weight`, `equivalence` ≤ 0, `distanceDecay`
  outside [0, 1], unknown `scope`, RAVE with `native.net` or `native.prior` (both add counts to the
  root's Q or decision), and either option with `opponentPolicy` `"brs"` (which moves the turn in the
  tree).
- Diagnostics: `examples/p67_probe.rs` (`stats`: AMAF coverage of root edges and the reply table's
  supply rate; `reuse`: what subtree reuse between moves would carry over, P8).

### Selection rule, interior expansion and opening rules (P9/P10)

`selection` replaces the tree's exploration term; three `candidates` keys give interior nodes what
P4 gives the root; `opening` adds two opening rules. Absent (or at their identity points: `rule`
`"puct"` with `cutoff` 0, the interior keys false/0, every `opening` number 0) the engine plays exactly
as before (parity tests, a 0.00 mirror, byte-identical self-play, `tests/p910.rs`;
`research_paper/v5_p9_p10_selection_results.md`). `selection` and `opening` refuse unknown keys.
Written from the idea (exploration driven by the prior and fading with visits, a cut-off, every legal
move expanded and value-initialised at every node, centre-first openings, large pieces early in
rollouts); no code or constant from Pentobi, every number a config value.

```json
"native": { "selection":  { "rule": "priorLog", "exploration": 0.2, "scope": "all", "countOffset": 1.0, "cutoff": 1.0 },
            "candidates": { ..., "interiorFull": true, "interiorScorer": "fitted", "interiorNoWidening": true,
                            "interiorInitVisits": 3.0 },
            "opening":    { "centreMaxOwnMove": 3, "centreSlack": 0.0, "rolloutMinSize": 5, "rolloutUntilPieces": 31 } }
```

- **`selection.rule`** `"puct"` (default): `Q + cPuct·p·sqrt(max(1, N))/(1 + n) + h`. `"priorLog"`:
  `Q + exploration·p·sqrt(N)·ln(N + 1)/(n + k) + h`, N the node's real visits, n the edge's visits,
  k = `initVisits` at a value-initialised root, `interiorInitVisits` at a value-initialised interior
  node, `countOffset` elsewhere. Q and the history term h are formed as before; the move choice
  (visits) and the early stop are unchanged. `scope` `"all"`, `"root"` or `"interior"` (the rest
  keeps PUCT).
- **`selection.cutoff`** c in (0, 1]: a child is skipped when `Q + c·B ≤` the best score so far, B the
  largest exploration term the node can give (`p_max` over the smallest denominator) plus the largest
  history term (|historyWeight| × the reward's range). At 1 the skip is exact: such a child cannot
  win, so no choice changes (tested), only time. Works under both rules.
- **`candidates.interiorFull`**: every legal move of an interior node is a child, scored by the fitted
  model over all of them and sorted (needs `interiorScorer` `"fitted"`); without it an interior node
  keeps today's size/centre funnel and `nodeShortlist` (24). **`interiorNoWidening`**: every interior
  child is selectable from the node's first selection. **`interiorInitVisits`** (`n0`, 0 = off):
  `Q_i = (W_i + n0·v_i)/(n_i + n0)` with `v_i = m·sqrt(p_i/p_max)`, m the node's current mean for its
  mover (as at the root; inverted for a paranoid search's opponents), an unvisited child scoring `v_i`.
  What already existed: `interiorScorer` `"fitted"` (the fitted score choosing and ordering the
  24-move interior shortlist out of the 48-move funnel); no interior node had all legal moves, value
  initialisation or no widening.
- **`opening.centreMaxOwnMove`** K / **`centreSlack`** d: at any searched node (root or interior) whose
  mover has placed fewer than K pieces, only legal moves with centre distance ≤ the smallest + d
  are candidates (centre distance: `placements().centre_distance`, mean over the piece's squares).
  The opening shortcut (`openingHeuristicMaxOwnMove`, 3 in the v5 configs) decides own moves 0–2
  before any search, so with the shortcut on and K ≤ 3 the rule never acts; the P9A arm turns the
  shortcut off.
- **`opening.rolloutMinSize`** S / **`rolloutUntilPieces`** M: in a `"sampled"` rollout, while fewer
  than M pieces are on the board (all seats), the mover's corner sampling considers only its pieces
  of at least S squares; if that finds no move, all its pieces. Refused with `rollout` `"all"` and
  with `lastGoodReply` (both would bypass it).
- Refused in `unsupported()`: unknown rule or scope, `exploration` or `countOffset` ≤ 0, `cutoff`
  outside [0, 1], `interiorFull` without the fitted interior scorer, negative `interiorInitVisits`,
  `selection` (rule `"priorLog"` or a cut-off) with `net` or `prior`, negative opening numbers,
  `rolloutMinSize` above 5.
- Package (P12, 2026-11-14): `rave` combines with value-initialised children and with `"priorLog"`.
  RAVE's β counts a child's initial visits (`initVisits` at the root, `interiorInitVisits` inside) as
  observations behind Q; `"priorLog"` reads the RAVE-blended Q and keeps its denominator (real visits
  + k), so AMAF samples move Q, not exploration; the cut-off stays exact. Base config with all of it
  (sampled rollouts): `configs/v5.0-ultra.json` (named 2026-11-14; identical to
  `configs/v5.0-pk-ultra.json`, the id its matches were logged under; `research_paper/v5_package_results.md`).
- Diagnostics: `examples/p910_probe.rs` (`shape`: tree shape of each config on recorded positions;
  `pentobi`: the same read from Pentobi's `save_tree` and log through GTP; `opening`: Pentobi's
  opening centre distances and piece sizes in recorded games) and `Engine::tree_shape`.
