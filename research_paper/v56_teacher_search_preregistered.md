# v5.6 pilot: does search information add to the network teacher in predicting Pentobi? (preregistered 2026-12-16)

Written and committed before the full extraction or any fit. Only a 96-game smoke run has been made, to check row alignment and timing; its numbers are not results.

**Why.** In v6 protocol 9 stage A2, a short v5.2 search's view of each candidate predicted Pentobi L5–L7's moves far better than the fitted n11 prior: +0.32 nats per decision at about 1,064 iterations, +0.49 at about 7,090. The current Pro (`v5.5e-pro`) already blends a neural teacher head into its root prior. Before investing in distilling search into the prior, this pilot measures the gain from search information *over the teacher*.

**Data.** The protocol-9 records and split:
- Pentobi 31.0 ladder, levels 5–7: 2,400 games, 173,939 decisions, the stage A n11 dump;
- held out: seeds with seed mod 3 = 2 (201 seeds); fitted on the other 399.

**Features** (`engine-rs/examples/v56_teacher_features.rs`, built with `--features ort`; ONNX Runtime 1.31.1 on the Mac CPU, one intra-op thread). Configs are `v5.5e-pro` with `device` cpu:
- **Teacher:** ln of the root prior with `native.net.rootBlend` 1.0, i.e. the `v5.5e-net` teacher head's softmax over the legal moves at temperature 1, read by `Engine::root_prior` (a read-only diagnostic added for this pilot). Floored at ln 1e-12.
- **Search:** the protocol-9 six search features (listed, visited, ln(1 + visits), visit share, value gap / sigmoid scale, top), from `Engine::search` with the shipped `v5.5e-pro` config. Budgets:
  - **primary:** 5 base iterations × `iterationScale` 208.8 ≈ 1,044 iterations, matching A2's short search;
  - **descriptive:** 34 base ≈ 7,100 iterations, matching A2's deeper search.
- Rng `stream(seed, 9, ply + 100·lone + 1,000·file)`.

Below own move 3, the search features describe v5's heuristic opening, as in A2.

**Models** (seat-aware: one logit per seat colour and band, 6-band n11 layout, L2 1e-3 on standardised training columns):
- **A:** n11 (39 features);
- **T0:** ln(teacher) alone;
- **T:** A + ln(teacher);
- **TS:** T + the six search features.

**Metric.** Held-out log-likelihood in nats per decision. Per-seed means, bootstrapped over the 201 test seeds (2,000 resamples, `random.Random(611)`, percentiles 49/1949).

**Endpoints:**
- **Primary:** TS − T at the primary budget.
- **Descriptive:**
  - T − A, T − T0, TS − A;
  - TS − T by band and by level;
  - how often the teacher's and the search's top move is Pentobi's move;
  - all of the above at the deeper budget.

**Decision rule (primary):**
- **Worth distilling:** lower bound > 0 and mean ≥ +0.10 nats per decision. Search carries substantial information the teacher lacks, so a distillation pilot (search-informed prior targets) is justified. The bar is about a third of A2's n11-to-search gain (+0.32).
- **Modest:** lower bound > 0, mean < +0.10. The teacher already captures most of it. Distillation is not started without Paul's decision.
- **Null:** lower bound ≤ 0. The teacher captures what a short search adds.

**Scope.** Prediction of Pentobi's moves, not playing strength. The teacher was trained for v5's own use, not to imitate Pentobi. *(Correction, 2026-12-17: wrong. The teacher head was trained on Pentobi's level-7 and level-8 moves; see [v5_hybrid_preregistered.md](v5_hybrid_preregistered.md). The design and analysis are unaffected.)* A gain here says where predictive information is, not that a distilled prior plays better.

Run: `tmp/v56/chain.sh` (caffeinated). Results: `research_paper/v56_teacher_search_mac/`.

**Result (2026-12-16): worth distilling, at the bar.**
- **Primary:** TS − T = +0.104 [+0.100, +0.109]; at about 7,100 iterations, +0.157 [+0.152, +0.162].
- **The teacher dominates:** T − A = +0.760.
- **Search's gain is late:** own moves 12–14 +0.29 (+0.39 deeper); own moves 0–5 ≤ +0.02.

[Results](v56_teacher_search_mac/README.md)
