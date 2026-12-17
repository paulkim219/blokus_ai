# Run the v6 opponent-information pilot on the PC

This is Stage 1 of the [v6 opponent-inference plan](../research_paper/v6_opponent_inference_plan.md). It measures the score a planner can gain from knowing three opponents' actual policies in a controlled Blokus league. It runs locally on CPU, generates its own midgames and uses the checked-in v5.2-Pro config and rollout table. Dependencies are Git, Python 3 and the Rust stable toolchain used for the native engine (tested with Rust 1.99). Use a WSL2 Linux shell on Windows. The first Cargo build may download the locked crates.

## First run

In the PC's existing Blokee clone, use a separate worktree to keep any current experiment on its own branch. Run these once:

```bash
git fetch origin codex/v6-opponent-replay
git worktree add --detach ../Blokee-v6-replay FETCH_HEAD
cd ../Blokee-v6-replay
python3 engine-rs/scripts/v6_opponent_replay.py --smoke --homogeneous
python3 engine-rs/scripts/v6_opponent_replay.py --smoke
python3 engine-rs/scripts/v6_opponent_replay.py --workers 2
```

The driver builds the release example. The homogeneous control must finish four rotations with identical per-candidate planning values, zero changed decisions and exactly zero paired gain. The mixed smoke verifies the ordinary path using small budgets. Default pilot output is under `tmp/v6-replay/pilot/`. Look for 32/32 completed seed blocks and `summary.json`. Progress prints after each completed block. Two workers is a conservative starting point for concurrent Pro searches; use one if WSL is memory constrained.

Rerun the same pilot command in this worktree after an interruption. A seed is saved by atomic rename after all four rotations finish. Partial seed blocks are recomputed. The driver checks the revision, release binary, config, learned table and experiment settings before resuming. Worker count may change. Use a different `--out` for an intentionally different experiment. For a wall-time estimate on your PC, run one full-budget block with `--seeds 1 --seed-base 146990100 --workers 1 --out tmp/v6-replay/timing`.

## What is paired

- **League.** The controlled opponents are three stochastic policies built from v5's fitted placement prior. The denial, frontier and center profiles respectively add +2.0 to opponent corners covered, +2.0 to new corners with two free neighbors, or −0.8 to distance from the center in each move band. Each samples a softmax over all legal moves. The three actual types are drawn independently and uniformly, then rotated with the hero across seats. In the homogeneous control both planners know that every opponent uses denial. These are authored experimental opponents.
- **Roots.** Each seed schedules one decision at the same own turn (9–14) in four games, one for each hero seat. The actual lineup generates the midgame; the hero plays the unmodified fitted policy in the prefix. Each root is reconstructed identically for both planners. The native v5.2-Pro search at budget 300 proposes up to four common candidate moves. The JSON record saves the full prefix (native placement IDs, −1 for pass), actual types, both choices and candidate estimates. Forced and unavailable decisions remain in the denominator with zero difference.
- **Choice.** For each candidate, the privileged planner plays 32 continuations with the true three policies. The generic planner knows the league distribution and draws three independent types once per continuation. Both use the same number of terminal continuations, common random numbers across arms and candidates, and the same unmodified fitted policy for later hero turns. The privileged planner learns the types, never the opponents' future random draws. The experiment matches continuation counts; it does not establish a wall-clock strength result for a deployed player.
- **Evaluation.** After each planner chooses, the selected moves are replayed to terminal against the *actual* three policies on 64 fresh paired continuations. Equal choices have zero difference by construction. Each outcome is hero score less the mean of the three other scores. The reported delta subtracts the generic planner's margin from the privileged planner's margin.
- **Readout.** `mean_paired_margin_gain` includes every scheduled decision. `changed_fraction` and `mean_gain_when_changed` show how often knowledge affected the choice and whether those changes paid. The percentile interval uses 2,000 bootstrap resamples of complete four-seat seed blocks. One block produces no interval. This estimates the effect of changing one sampled midgame decision; it does not sum gains over an entire game.
- **Interpretation.** A positive pilot motivates testing whether the observable history can recover that information against unseen opponents. A wide interval is inconclusive. A negative result can reflect candidate quality, finite planning samples, or small opportunity in this league. This runner neither trains an observer nor establishes a Pro/Ultra win against Pentobi. The prediction, intervention and promotion experiments are later stages of the plan.

The default pilot uses fresh development seeds starting at 146,000,000. The smoke output is for execution checks only. For sensitivity checks, the CLI supports `--planning`, `--evaluation`, `--seed-base`, `--seeds` and `--out`. Freeze these and a fresh block before a confirmation.

## PC follow-up: choosing and discovering moves

From the PC's WSL Blokee clone, create a fresh detached worktree for the follow-up. This works when the earlier pilot worktree already exists and keeps both sets of outputs available. Run these commands in order:

```bash
git fetch origin codex/v6-opponent-replay
git worktree add --detach ../Blokee-v6-discovery FETCH_HEAD
cd ../Blokee-v6-discovery
python3 engine-rs/scripts/v6_opponent_replay.py --followup --smoke --homogeneous
python3 engine-rs/scripts/v6_opponent_replay.py --followup --smoke
python3 engine-rs/scripts/v6_opponent_replay.py --followup --workers 2
```

For an existing follow-up worktree at this revision, start with the Python commands. Use the same final command to resume. Outputs go under `tmp/v6-replay-followup/pilot/`. The completed run has 32 seed files (147,000,000–147,000,031), a manifest and a summary. Copy that directory to retain or share the raw evidence. This CPU diagnostic generates its own games. Timing a separate development block on the PC is possible with `--followup --seeds 1 --seed-base 147990200 --workers 1 --out tmp/v6-discovery-timing`. Run separately from time-sensitive benchmarks.

### Fixed protocol

Use the original pilot’s v5.2-Pro candidate generator and league to isolate what changed. Each of the 128 scheduled decisions receives five planners: a generic population prior, an independent repeat of that prior, exact opponent policies (oracle), a Bayesian estimate from observable moves, and the same three estimates assigned cyclically to the wrong opponent seats. The Bayesian observer starts from the league prior and updates the acting seat using the probability its candidate policies assigned to the chosen placement among all legal alternatives at that turn. The observer knows the three possible synthetic strategies. Synthetic likelihoods make this a favorable case for inference. A pass supplies no preference evidence. Only the oracle and the independent scoring simulator receive the actual identities. In homogeneous mode the known prior is a point mass for all arms.

1. Generate up to four native candidates. Outside this shortlist, take up to eight legal moves ranked by the fitted population prior. Each planner nominates one outside move using 16 terminal samples per available move. Record the union of the native moves and all nominees. This tests discovery within a bounded candidate set.
2. Score the pooled candidates at 32 and 128 continuations per planner. The first 32 draws are a prefix of the 128. All planners except the independent generic repeat share their random draws. Nomination, ranking, and final scoring use distinct streams. The available list for each comparison is set before using final scores.
3. Evaluate **every pooled candidate** against the actual three policies with 64 fresh paired terminal draws per move. Measure final score minus the opponents’ mean score. Report changes over all scheduled decisions, including passes and forced moves. The 95% intervals resample complete four-seat seed blocks. Multiple secondary intervals are descriptive.

### Reading summary.json

- Start with `budgets["128"].exact_information_base`, the primary comparison. It measures how much exact information buys on the same native shortlist. Compare with `sampling_noise_base` at each budget to see how often two independent generic runs disagree. The signed noise gain is centered on zero in expectation. The field `extra_exact_information_gain_high_minus_low_base` gives the paired budget interaction.
- For discovery, `oracle_own_vs_generic_nomination` holds the selector fixed and changes which extra move it may use. `exact_information_own` compares each planner with its own nominee. `exact_information_pool` gives both access to every nominee, including the oracle’s, to isolate choice on a common list.
- For attainable gain in this league, compare `observable_history_own` and `correct_vs_wrong_history_own`. The repeat planner deliberately samples independently even in homogeneous smoke. Generic, oracle, history and wrong-history must agree exactly in that smoke on the same list.
- Treat the 32 blocks as a development screen. Compare margins and confidence intervals as well as changed decisions. A promising comparison needs fresh seeds and opponents before tuning a playing tier. Full-game Pro or Ultra strength, GPU training and wall-clock parity are separate experiments.

The [architecture proposal](../research_paper/v6_opponent_inference_plan.md#after-the-first-pc-pilot) describes the subsequent model and match experiments.

## Held-out opponent transfer screen

The first follow-up’s Bayesian and exact-policy planners chose the same move on 125 of 128 roots when each could nominate its own extra move. The estimated gain from using history over generic planning was +0.063 points per scheduled decision (95% interval −0.078 to +0.185). This screen asks whether the **frozen** history observer improves score against unfamiliar policies. [First follow-up data](https://github.com/paulkim219/blokus_ai/tree/275da47521ab241ca1b842b4f52a7134bac55b2d/research_paper/v6_opponent_replay_followup_pc)

Run in the existing WSL **discovery worktree**:

```bash
git fetch origin codex/v6-opponent-replay
git merge --ff-only FETCH_HEAD
python3 engine-rs/scripts/v6_opponent_replay.py --transfer --smoke
python3 engine-rs/scripts/v6_opponent_replay.py --transfer --workers 2
```

The CPU runner writes each complete four-seat block atomically and resumes it using the same command. Keep its worktree at the fetched revision for the duration. The primary result appears in `tmp/v6-replay-transfer/screen/summary.json` under `primary`; save the entire screen directory. The previous screen has a separate output directory. For timing, use a separate block with `--transfer --seeds 1 --seed-base 148990200 --workers 1 --out tmp/v6-transfer-timing`.

**Frozen protocol.** Draw each opponent independently and uniformly from three held-out stochastic policies, then rotate the lineup with the hero. One policy uses the frozen N11 L7 imitation fit. Another adds +1.5 to next-seat corner coverage and +1.0 to local attachment coverage in the N11 pooled fine-band fit. The third adds +0.8 to board-edge cells and −1.0 to own corners lost in the N11 pooled fit. These are simulator policies built from fitted move distributions. Testing the actual Pentobi executable requires a later match. Public prefixes and held-out scoring use the new policies. The generic planner and Bayesian observer continue to model only the original denial, frontier and center profiles. The oracle alone plans with the true generators. Both non-oracle planners can choose only their native shortlist plus their own nominee for the primary comparison.

Use 128 fresh seed blocks starting at 148,000,000, four rotations, one scheduled decision per rotation, 128 planning continuations and 64 fresh scoring continuations per candidate. Keep forced and unavailable decisions. **Primary endpoint:** paired final score margin of correct observable history minus generic planning, each with its own nominee, averaged over all 512 scheduled decisions. A positive lower 95% seed-block bootstrap bound justifies testing the frozen observer against actual engines in full games at equal wall time. An interval spanning zero leaves the strength gain unresolved. Report the upper bound as well. Wrong-seat, oracle, lower-budget, and pooled-shortlist comparisons are secondary.

To distinguish prediction from decision quality, `history_prediction_gain_nats_per_action` is the mean log probability gain over the generic predictor for the observed opponent moves. Each prediction uses only preceding public actions, after three earlier non-forced choices by that seat. Positive means history predicted moves better. A positive predictive gain alongside an inconclusive score gain suggests investigating which replies can change a move’s payoff. An oracle gain with little predictive gain instead motivates improving the observer.

## Separate the population prior from exact opponent knowledge

Run `python3 engine-rs/scripts/v6_opponent_replay.py --transfer --population --workers 2` for protocol 4. This additional diagnostic writes to `tmp/v6-replay-population/screen`. The original transfer protocol and output directory remain available. The new planner samples one held-out policy per opponent per continuation from the true uniform population. Only the oracle receives the actual assignment. All existing random streams remain paired.

Read `oracle_vs_population_own` for the value of the exact lineup above the correct prior and `population_vs_generic_own` for the effect of the prior alone. The two differences add up to `exact_information_own` on every decision. Use `base` for the common native shortlist. The pooled set can grow when the additional planner proposes another move.

[Mac transfer results and archived records](../research_paper/v6_opponent_replay_transfer_mac/README.md)

## Lineup-aware control: is seat identity worth anything? (protocol 5, preregistered 2026-12-15)

Written and committed before any protocol-5 decision is replayed. Protocol 4 found the oracle +0.100 [+0.045, +0.157] above the correct population prior at 128 planning draws (−0.022 at 32). This control asks how much of that needs to know *which* opponent sits in which seat, rather than *which three* policies are at the table.

**New planner, `lineup`.** It is given the actual three opponent policies of the decision but not their seats. In each continuation it assigns them to the three opponent seats by one of the six seat permutations and keeps that assignment for the whole continuation. Permutations are balanced: continuations are taken in cycles of six, and each cycle uses all six permutations once in an order shuffled by a dedicated stream (`stream(seed, 50 + stage, cycle)`, i.e. channels 70 for nomination and 80 for planning). That stream is used by no other planner and never touches the playout stream, so `lineup` shares every playout draw with `generic`, `oracle` and `population` (channel `stage + 1`). It nominates its own outside move like the other planners. Candidate generation, nomination, planning budgets, the held-out scoring draws (channel 40) and the other six planners are unchanged.

**Identity gate (checked by the runner on every block; any failure stops the run).** When the three opponents use the same policy, every permutation is the actual assignment, so `lineup` must equal `oracle` exactly: identical planning vectors at both budgets and the same nominee. In the archived run (seeds 148,000,000–127) that is 18 of 128 blocks. On the archived seeds, the six existing planners' planning margins and the evaluation margins for every candidate that also appears in the archived protocol-4 records must reproduce those records exactly (checked after the run, before reading any lineup contrast).

**Runs.**
1. *Continuity (descriptive):* the archived 128 seed blocks, 148,000,000–148,000,127 (512 decisions). These decisions have been analysed three times already; they decide nothing.
2. *Deciding run:* 512 fresh seed blocks, 149,000,000–149,000,511 (2,048 decisions), never used before.
Both at 32 and 128 planning draws, 64 fresh scoring draws, four native candidates at root budget 300, 16 nomination samples, all decisions counted (forced and unavailable ones as zero).

**Primary endpoint (deciding run, 128 draws, `own` scope):** `oracle_vs_lineup_own`, the paired final-margin difference per scheduled decision, with the 95% seed-block bootstrap interval (2,000 resamples of whole four-seat blocks).
**Secondary:** `lineup_vs_population_own` at 128 draws (same run). Everything at 32 draws, the `base` and `pool` scopes, `lineup_vs_generic`, and all continuity-run numbers are descriptive. The share `lineup_vs_population / oracle_vs_population` is reported descriptively only; it is a ratio of two noisy differences and decides nothing.

**Decision rule.**
- Primary lower bound > 0 → knowing who sits where is worth something beyond knowing the lineup → pursue per-player adaptation.
- Otherwise, secondary lower bound > 0 → the value is in the table's composition → prioritise estimating the table's composition.
- Otherwise → inconclusive; report the number of seed blocks needed to detect a +0.05-point primary difference (half the protocol-4 oracle gain) with 80% power at two-sided α = 0.05, from the observed SD of per-block means.
- If the primary lower bound > 0 *and* the secondary lower bound > 0, both parts carry value; per-player adaptation is pursued and composition estimation is reported as contributing.

This remains a synthetic-league diagnostic: it does not estimate strength against Pentobi or in full games, and it says nothing about whether an observer can recover either kind of knowledge from public history.

Run: `python3 engine-rs/scripts/v6_opponent_replay.py --transfer --lineup --workers N` (continuity; output `tmp/v6-replay-lineup/screen`), then the same with `--seed-base 149000000 --seeds 512 --out tmp/v6-replay-lineup/fresh`.

**Result (2026-12-15):** primary +0.053 [+0.028, +0.081] on the fresh run, so per-player adaptation; composition adds +0.004 [−0.025, +0.031]. [Protocol-5 results](../research_paper/v6_opponent_replay_lineup_mac/README.md)

## Can a game's history identify the seats, given the right family? (protocol 6, preregistered 2026-12-16)

Written and committed before any protocol-6 replay. Protocol 5 found that knowing which opponent sits where is worth +0.053 [+0.028, +0.081] per decision over the correct population prior, and that the table's composition alone adds nothing. The frozen observer cannot recover that, but it models the wrong family (denial, frontier, center). This protocol asks the next question: with the *correct* family, does the public history before a decision identify the seats well enough to capture the oracle's advantage?

**New planner, `family_history`.** The same Bayesian update as `history` (the acting seat's posterior multiplied by the probability each candidate policy gave the chosen placement among all legal ones; passes carry no evidence), but over the three held-out policies, starting uniform, which is the true population. Its continuations draw each opponent's policy from its posterior with the same uniform draw the `population` planner uses (which equals `population` when the posterior is uniform). It nominates its own outside move. This planner is privileged: it knows the held-out family, so it is an upper bound for an observer that must learn the family. Everything else (seven existing planners, candidates, streams, budgets, scoring) is unchanged.

**Run.** 512 fresh seed blocks, 150,000,000–150,000,511 (2,048 decisions), 32 and 128 planning draws, 64 scoring draws, as in protocol 5.

**Primary:** `family_history_vs_population_own` at 128 draws, with a 95% seed-block bootstrap interval. **Secondary:** `oracle_vs_family_history_own` at 128 (the gap history leaves), and the per-action log-likelihood gain of the family posterior over the uniform family predictor on observed opponent moves (`family_prediction_gain_nats_per_action`, same warm-up rule as `history_prediction_gain_nats_per_action`). Everything else is descriptive.

**Decision rule.**
- Primary lower bound > 0 → a game's history can identify seats when the family is right → next, an observer that learns the family (from earlier games or a policy embedding) and is scored against this planner.
- Primary interval includes 0 and secondary lower bound > 0 → the history before a midgame decision is too short to identify seats even with the right family → per-player adaptation needs memory across games (the same opponent in several games), or is not viable within one game.
- Both include 0 → inconclusive; report the blocks needed for +0.03 at 80% power.

**Checks:** posteriors are valid probability vectors; the six protocol-4 planners and `lineup` keep their paired streams (they share random draws with the new planner by construction).

Run: `python3 engine-rs/scripts/v6_opponent_replay.py --transfer --family --workers N --seed-base 150000000 --seeds 512 --out tmp/v6-replay-family/fresh`.

**Result (2026-12-16):** primary +0.044 [+0.015, +0.075]; oracle gap +0.017 [−0.005, +0.038]. [Protocol-6 results](../research_paper/v6_opponent_replay_family_mac/README.md)

## Can the advantage survive learning the family from earlier games? (protocol 7, preregistered 2026-12-16)

Written and committed before any protocol-7 training game, fit or replay. Protocol 6: Bayesian history over the *true* held-out family beats the population prior by +0.044 [+0.015, +0.075]. Both planners were privileged. Here the planner's only knowledge of the opponents comes from earlier games. The design was agreed with the user after a descriptive feasibility check (`research_paper/v6_learned_family_draft.md`, `c485f3f1`; seeds 151,000,000–999, used only to choose G). Labels are available only in training. At evaluation the observer infers each seat from public moves.

**Training games.** `engine-rs/examples/v6_league_games.rs` (unchanged from `c485f3f1`):
- the hero seat (seed mod 4) plays the base v5 prior, as the replay's hero does before the evaluated decision;
- each other seat plays one of the three held-out policies, drawn uniformly per seat;
- each policy's seats are labelled.

Samples:
- **A:** 153,000,000–153,000,255 (256 games);
- **B:** 153,001,000–127; **C:** 153,002,000–127; **D:** 153,003,000–127 (128 games each).

**Fit.** Per policy, the n11 model: a multinomial logit over all legal moves, 39 features, bands [0, 3, 6, 9, 12, 15, 22], L2 1e-3 on standardised columns, L-BFGS. It uses every decision that policy made in the training games, and nothing else. There are seven fits:
- **A128 (primary):** the first 128 games of A;
- **A32, A64, A256:** the first G games of A (a nested learning curve);
- **B128, C128, D128:** replicates.

Each fit is a JSON list of three models, in the order l7-imitation, next-seat-response, edge-preservation. Its SHA-256 is recorded in the replay manifest.

**New planners** (models 7–9 of the league are the fitted ones; the true held-out policies stay at 4–6 and are used only by `oracle`, `lineup`, `population`, `family_history` and the scoring draws):
- `learned_population`: the population planner, but its continuations simulate the fitted models;
- `learned_history`: `family_history`'s Bayesian update and draws over the fitted models;
- both nominate their own outside move;
- the eight protocol-6 planners are unchanged and keep their streams, and only the shared candidate pool gains the new nominees.

**Run.** Per fit, 1,024 fresh seed blocks, 152,000,000–152,001,023 (4,096 decisions); the same blocks for all seven fits. 128 planning draws (32 nested), 64 scoring draws. The evaluation always uses the true policies.

**Endpoints (`own` scope, 128 draws, 95% seed-block bootstrap):**
- **Primary (fit A128):** `learned_history_vs_learned_population_own`.
- **Secondary (A128):** `family_history_vs_learned_history_own`, the cost of learning.
- **Descriptive:**
  - `learned_population_vs_population_own`;
  - the learned posterior's prediction gain in nats per action (same warm-up rule as protocol 6);
  - the same endpoints for A32, A64, A256, B128, C128 and D128;
  - each fit's log-likelihood per action on the feasibility test games (151,000,000–999, seeds ending in 4 or 9) against the true policies'.

**Decision rule (primary):**
- **Pass:** lower bound > 0 → protocol 8, unlabelled learning (EM). Labelled **strong pass** if also the point estimate ≥ +0.030. That label is descriptive, not a second test.
- **Inconclusive:** the interval spans 0 → report the blocks needed to resolve +0.030 at 80% power.
- **Fail:** upper bound < 0 → investigate the fits and the posterior's calibration before more observer work.
- **Replicates:** if the primary passes but any of B128, C128 or D128 has a lower bound below 0, the result is labelled *depends on the training sample*. All four 128-game intervals are reported, including the smallest.
- **Caveat:** the intervals are conditional on each fit. They describe evaluation uncertainty, not training uncertainty. The replicates are the check on the training sample.

**Checks:**
- **Identity gate (before any primary replay):** with the true policies supplied as the "fitted" models, `learned_population` must equal `population`, and `learned_history` must equal `family_history` (planning vectors and nominees), on 8 smoke blocks 152,900,000–007.
- **Validity:** posteriors are valid probability vectors, and the protocol-6 validation still holds.

Run: `V6_LEARNED_MODELS=<fit.json> python3 engine-rs/scripts/v6_opponent_replay.py --transfer --learned <fit.json> --workers 12 --seed-base 152000000 --seeds 1024 --out tmp/v6-replay-learned/<fit>`.

**Result (2026-12-16):**
- **Primary (A128):** +0.033 [+0.015, +0.051], a strong pass. The cost of learning is +0.011 [−0.008, +0.029].
- **Replicates:** B128 +0.028 [+0.008, +0.047]; C128 +0.009 [−0.012, +0.030]; D128 +0.019 [−0.000, +0.037]. So the result is labelled *depends on the training sample*.
- **Learning curve:** the cost of learning is +0.043, +0.021, +0.011 and −0.003 at 32, 64, 128 and 256 games (one sample each).
- **Pooled over the four 128-game fits** (descriptive): +0.022 [+0.011, +0.033]. A256 minus that average: +0.010 [−0.011, +0.030].
- **Next:** protocol 8, unlabelled learning (EM).

[Protocol-7 results](../research_paper/v6_opponent_replay_learned_mac/README.md)

## Can useful opponent policies be discovered from unlabelled game records? (protocol 8, preregistered 2026-12-16)

Written and committed before any protocol-8 training game, fit or replay. Protocol 7 fitted the held-out family from labelled games. Here the training games carry no opponent labels. The policies must be discovered as a mixture, then used by the unchanged protocol-7 planners (`learned_population`, `learned_history`; replay code `68d81507`, unchanged).

**Training games.** `v6_league_games` (unchanged), four independent samples of 256 games:
- **S1:** 154,000,000–255;
- **S2:** 154,001,000–255;
- **S3:** 154,002,000–255;
- **S4:** 154,003,000–255.

The unlabelled fit sees every opponent seat's decisions (not the hero's), grouped by seat-game (game seed, seat), with no policy labels. Labels are used only for the labelled control, and for reporting how well the discovered components match the true policies.

**Unlabelled fit (EM)** (`ml/v6_fit_unlabelled_family.py`):
- **Model:** a mixture of three components, each a 6-band n11 logit (bands [0, 3, 6, 9, 12, 15, 22], 39 features, L2 1e-3 on standardised columns).
- **Latent identity:** one per seat-game, so an opponent keeps one type for the whole game.
- **Mixing weights:** fixed at 1/3, matching the planners' uniform prior. The planners already assume three equally common types, as the true population is.
- **E-step:** responsibilities ∝ ∏ over the seat-game's decisions of p_k(chosen move).
- **M-step:** per component and band, a logit fitted with each decision weighted by its seat-game's responsibility, by L-BFGS warm-started from the previous weights.
- **Stopping:** when the mean training log-likelihood per decision improves by less than 1e-5, or after 60 iterations.
- **Initialisation:** 8 deterministic restarts (numpy `default_rng(r)`, r = 0–7), each drawing Dirichlet(1, 1, 1) responsibilities per seat-game.
- **Selection:** the restart with the highest final training log-likelihood. No replay outcome and no label is consulted.
- **Component order:** by descending total responsibility, a rule that uses no labels.

**Labelled control:** the protocol-7 fit (`ml/v6_fit_learned_family.py`) on the identical 256 games of each sample.

**Runs.** Eight replays: U1–U4 (unlabelled) and L1–L4 (labelled). Each runs the protocol-7 command on the same 1,024 fresh seed blocks, 155,000,000–155,001,023, with 128 planning draws (32 nested) and 64 scoring draws. A descriptive ninth run, U1-low, uses S1's lowest-likelihood restart.

**Cross-run pairing.**
- **Per decision:** a planner's value is the scoring value of the move it picks in the `own` scope.
- **Shared scoring:** scoring draws and the true policies are shared across runs, so the same move has the same value in every run. The read-out checks this on every shared candidate and stops on any mismatch.
- **Averages:** four-fit averages are taken per decision, then bootstrapped over seed blocks (2,000 resamples, seed 611).

**Endpoints (`own` scope, 128 draws):**
- **Primary:** the unlabelled history advantage averaged over U1–U4, i.e. the per-decision mean over the four fits of `learned_history − learned_population`.
- **Secondary:** the cost of removing labels, mean over k of `learned_history(L_k) − learned_history(U_k)`.
- **Descriptive:**
  - each fit's history advantage;
  - the labelled four-fit average;
  - `learned_history(U) − population` and `family_history − learned_history(U)`, as four-fit averages;
  - the prediction gain;
  - each selected fit's agreement with the true labels: the fraction of seat-games whose highest-responsibility component matches its true policy, under the best permutation;
  - every restart's final training log-likelihood and its agreement with the selected restart;
  - U1-low against U1.

**Decision rule (primary):**
- **Strong pass:** lower bound > 0 and mean ≥ +0.020.
- **Pass:** lower bound > 0.
- **Inconclusive:** the interval spans 0.
- **Fail:** upper bound < 0.

Individual fits, the cost of removing labels and the sensitivity to initialisation are reported separately. Intervals are conditional on the fitted models.

**Checks:**
- **Shared scoring:** the cross-run value check above.
- **Lineup identity:** holds in every run.
- **Validity:** the protocol-7 validation passes.
- **EM likelihood:** never decreases by more than 1e-9 per decision between iterations; any violation is reported.

**Result (2026-12-16):**
- **Primary:** +0.012 [+0.001, +0.024], a pass (not strong).
- **Cost of removing labels:** +0.010 [+0.001, +0.020]. The labelled controls on the same games average +0.024 [+0.012, +0.035].
- **Individual fits:** U1 +0.025, U2 +0.006, U3 +0.017, U4 +0.001. The components match the true policies on 86–89% of seat-games, and the unlabelled fits recover most of the labelled prediction gain (0.051–0.055 vs 0.056–0.059 nats per action).
- **Initialisation:** restarts end within 2e-4 nats per decision and agree on ≥ 0.967 of seat-games. U1-low minus U1 is +0.007 [−0.009, +0.022].
- **Context on these blocks:** unlabelled history vs population is +0.007 [−0.009, +0.025]; even true-family history vs population is only +0.015 [−0.005, +0.035].
- **Checks:** 0 cross-run mismatches in 254,262 shared candidates; lineup identity 540 of 540 in every run; no EM likelihood drops.

[Protocol-8 results](../research_paper/v6_opponent_replay_unlabelled_mac/README.md)

## Can real opponents be identified from their moves? (protocol 9, stage A, preregistered 2026-12-16)

Written and committed before any protocol-9 fit or evaluation. The records already existed, generated for the v5.3 benchmark ladder before this protocol was conceived; only their size has been looked at (the feature dump's decision and seat-game counts).

Protocols 6–8 showed that history-aware planning works against a synthetic league built from the fitter's own model family. Protocol 9 asks whether it survives an independently developed opponent: Pentobi.
- **Stage A (this protocol):** can opponents be identified from their moves?
- **Stage B:** does identification improve decisions? Alternative moves replayed against real Pentobi processes, history vs population planning at equal compute. Preregistered separately, only if stage A passes.
- **Stage C:** full games. A mixed-opponent match runner and a playable v6 challenger against v5.5e Pro, only after a positive stage B.

**Records.** Pentobi 31.0 ladder games at levels 5–7 (`tmp/v53/S3/ladder-{L5-vs-L6,L6-vs-L5,L6-vs-L7,L7-vs-L6}.moves.jsonl`, copied to `tmp/v6-pentobi/records/` with their SHA-256 in `SHA256`):
- 2,400 games, 600 seeds, each seed in four rotations of the lone seat;
- in each game one Pentobi process per seat: the lone seat at the challenger level, the other three at the champion level, so every seat's level is known;
- 9,600 seat-games (one seat in one game), 173,939 decisions;
- by level: L5 3,200 seat-games, L6 4,800, L7 1,600.

Pentobi plays its first moves from a book shared by all levels. Those decisions are kept; they carry little evidence, the same for every predictor.

**Split.** Complete seeds: a seed is held out if seed mod 3 = 2 (201 of 600 seeds), with all four rotations and all four seats. Every model is fitted on the other 399 seeds only.

**Models** (all 6-band n11 logits as in protocols 7–8: bands [0, 3, 6, 9, 12, 15, 22], 39 features, L2 1e-3 on columns standardised per band on the training decisions; features stored as float32, scores and softmax in float64):
- **Pooled P:** one logit on all training decisions.
- **Seat-position S:** one logit per seat colour. This is information the planner already has, so it is the baseline that identification must beat. Without it, a mixture that sorts seat-games by seat position would look like identification.
- **Labelled L5, L6, L7:** one logit per Pentobi level.
- **Unlabelled U:** EM, as in protocol 8, over a mixture of K = 3 components with one latent type per training seat-game, keyed by (file, seed, lone seat, seat). One change: the mixing weights are estimated (M-step: the mean responsibility), because the real population is not balanced (levels 1/3, 1/2 and 1/6 of seat-games). 8 restarts (Dirichlet(1, 1, 1), numpy `default_rng(r)`, r = 0–7); the same stopping rule (improvement below 1e-5 per decision, or 60 iterations); the restart with the highest final training log-likelihood is selected. No label is consulted for fitting or selection. K = 3 matches the number of levels, but the components need not correspond to levels.

**Predictors.** At checkpoint n ∈ {3, 5, 8, 12}, a held-out seat-game is eligible if it has more than n decisions and the next seat of the same game ((seat + 1) mod 4) has at least n. Its decisions n + 1 to the end are scored with a posterior frozen after the first n:
- **P:** pooled.
- **S:** the seat's colour model.
- **Labelled oracle:** the seat's true level model (reference; uses the test label).
- **Labelled history:** posterior over L5–L7, with the training level shares as prior, from the seat's first n decisions.
- **Unlabelled population:** Σₖ wₖ pₖ, with no history.
- **Unlabelled history:** posterior ∝ wₖ ∏ pₖ over the seat's first n decisions.
- **Unlabelled wrong seat:** the same posterior, from the next seat's first n decisions in the same game.

**Aggregation.** Log-likelihood differences are in nats per decision. For each test seed and checkpoint: the mean over that seed's eligible scored decisions. Then the unweighted mean over the four checkpoints (over the checkpoints the seed has). Bootstrap over the 201 test seeds: 2,000 resamples, `random.Random(611)`, percentiles 49/1949.

**Endpoints:**
- **Primary:** unlabelled history − P.
- **Required controls:**
  - unlabelled history − unlabelled wrong seat (is the evidence seat-specific?);
  - unlabelled history − S (does identification beat what the planner already knows?).
- **Secondary:** unlabelled history − unlabelled population; labelled history − P; labelled oracle − P (how much levels differ at all); unlabelled history − labelled history.
- **Descriptive:**
  - every comparison at each checkpoint;
  - the selected fit's agreement with the true levels on training and test seat-games (best permutation), each component's level composition and its weight;
  - the restart table (final likelihood, agreement with the selected restart, iterations, likelihood drops).

**Decision rule:**
- **Pass (go to stage B):** primary lower bound > 0; both required controls' lower bounds > 0; and primary mean ≥ +0.010 nats per decision. The magnitude bar is set because in protocol 7, fits whose history added at most about +0.01 nats per action (A32, A64) had planning gains indistinguishable from 0.
- **Detectable but small:** all three lower bounds > 0 but primary mean < +0.010. Reported; stage B only by the user's decision.
- **Fail:** any of the three lower bounds ≤ 0. Identification of real opponents is not shown. Next, the 512-game synthetic diagnostic (separating data shortage from model limits) and richer opponent features.

Code: `ml/v6_pentobi_discovery.py`. Run log and results: `research_paper/v6_pentobi_discovery_mac/`.

**Result (2026-12-16): fail.**
- **Primary:** +0.0007 [−0.0005, +0.0020].
- **Seat-position control:** −0.0037 [−0.0054, −0.0020]. The wrong-seat control is +0.025, but only because EM's components split by seat colour (agreement with levels 0.38, below the 0.50 majority baseline).
- **Levels barely differ through n11 features:** the labelled oracle beats pooled by +0.006 [+0.004, +0.008]; seat colour alone gives +0.004.
- **Next:** more Pentobi data is unlikely to explain the small level gain, but this says nothing about how more synthetic data affects unlabelled fitting, so the 512-game diagnostic is deferred, not resolved.
- **Exploratory follow-up (the user's):** the levels are distinguishable (L5 vs L7 balanced accuracy 69–81% after 3–12 moves), but against seat colour, labelled history is −0.0001 [−0.0019, +0.0017] and the known level +0.0015 [−0.0011, +0.0038].

[Protocol-9 stage A results](../research_paper/v6_pentobi_discovery_mac/README.md)

## Does search-aware prediction make the opponent's level matter? (protocol 9, stage A2 pilot, preregistered 2026-12-16)

Written and committed before any search feature is computed or any A2 model is fitted. Stage A showed that Pentobi levels 5–7 are distinguishable, but through n11 features the level barely predicts the next move beyond seat colour. Levels differ mainly in search strength, so this pilot adds what a short v5 search thinks of each candidate. Stage B stays closed.

**Data.** The stage A dump: Pentobi 31.0 levels 5–7, 2,400 games, 173,939 decisions. Same split: held-out seeds have seed mod 3 = 2; the other 399 seeds are for fitting.

**Search features** (`engine-rs/examples/v6_search_features.rs`). For every decision, `Engine::search` runs from the Pentobi seat's position with the v5.2 base config (`configs/v5.2.json`) at 300 base iterations (× `iterationScale` 3.545, about 1,064 iterations); the recent placements are set as in play; Rng `stream(seed, 9, ply + 100·lone + 1,000·file)`. Each legal candidate gets six features:
- listed (in the returned ranking);
- visited (visits > 0);
- log(1 + visits);
- visits / the decision's maximum visits;
- the value gap to the best visited move, divided by the sigmoid scale (0 if unvisited);
- top (ranked first).

v5.2 returns all legal moves at the root (`rootFull`). Below own move 3, it uses its heuristic opening, and in sealed regions its packer; there, visits are synthetic ranks. Each decision's source is recorded. A descriptive repeat uses 2,000 base iterations (about 7,090).

**Models** (seat-aware: one logit per seat colour and band, 6-band n11 layout, L2 1e-3 on standardised training columns):
- **A:** n11 features (39), i.e. stage A's seat-position model.
- **B:** A + the 6 search features.
- **C:** B + each search feature × 1[L5] and × 1[L7] (L6 is the base), i.e. the known opponent level, acting through how closely the opponent follows the search.

**Metric.** Log-likelihood of each held-out decision, in nats per decision. Per test seed, the mean over its decisions; bootstrap over the 201 test seeds (2,000 resamples, `random.Random(611)`, percentiles 49/1949).

**Endpoints:**
- **Primary (v6): C − B.** Does knowing the level add predictive value once search is known?
- **Secondary (v5): B − A.** Do search features predict Pentobi's moves at all?
- **Descriptive:**
  - C − B within L5, L6 and L7 seats, and by band;
  - how often the search's top move is Pentobi's move, by level;
  - all of the above at 2,000 base iterations.

**Decision rule (primary):**
- **Level matters:** lower bound > 0 and mean ≥ +0.010. v6 continues: stage A identification is repeated with search-aware models, then stage B.
- **Small:** lower bound > 0, mean < +0.010.
- **Null:** lower bound ≤ 0.

Under *small* or *null*, opponent identification against Pentobi 5–7 is closed. v6 is redirected towards behaviour differences that change the best move, with more diverse opponents, including humans. B − A is reported for v5 either way.

**Secondary diagnostic (descriptive, after the pilot).** Labelled per-level models across levels 1–7 (all 8,800 ladder games, the same seed rule), each compared with the seat-colour model.

**Result (2026-12-16): small.**
- **Primary:** C − B = +0.0061 [+0.0049, +0.0074]; at 2,000 base iterations, +0.0056 [+0.0044, +0.0066].
- **Where the level adds:** mostly in own moves 0–2 (+0.026, likely book differences); 0.001–0.004 in the middlegame.
- **Decision:** opponent identification against Pentobi 5–7 is closed; v6 is redirected as preregistered.
- **Secondary (v5):** B − A = +0.322 [+0.315, +0.329], and +0.488 at 2,000 base iterations. Search features predict Pentobi's moves far better than the n11 prior, most in own moves 9–14.

[Protocol-9 stage A2 results](../research_paper/v6_search_prediction_mac/README.md)

**Secondary diagnostic result (2026-12-16, descriptive).**
- **Across L1–L7, the known level beats seat colour by +0.082 [+0.077, +0.088] nats per decision.** That is U-shaped around L4: L1 +0.210, L4 +0.003, L7 +0.259.
- **The n11 features do see playing strength.** Stage A's failure reflects how alike adjacent strong levels play, not a representation that is blind to strength. Opponent identification pays when the opponent population is diverse.

[Level-oracle diagnostic](../research_paper/v6_level_oracle_mac/README.md)

## Can individual opponents be identified at a mixed-strength table? (protocol 10, stage A, preregistered 2026-12-16)

Written and committed before any protocol-10 game. In the protocol-9 ladder, 93.3% of the level variance was between games, so the L1–L7 diagnostic's +0.082 may reflect recognising the table's strength rather than individual players. Here every table holds three very different opponents. Identification must come from within the game.

**Games** (`blokee-pentobi --mode pentobi-mixed --mixed-levels 1,4,7`):
- one Blokee seat, `configs/v5.2.json` at budget 300, rotated through the four seats;
- three Pentobi 31.0 seats at levels 1, 4 and 7, each in its own process (seat-derived seeds, book on, one thread). Their order over the three seats is drawn per game by `mixed_order(seed, Blokee seat)`, uniform over the six permutations;
- seeds 156,000,000–156,000,599 × 4 rotations = 2,400 games, each with one L1, one L4 and one L7 seat;
- smoke games at 156,900,000–001 (not results).

**Split.** Held out: seeds with seed mod 3 = 2, all rotations. Fitted on the rest.

**Models** (n11 6-band logits, L2 1e-3 on standardised training columns):
- **seat-aware level models** p_{ℓ,c}: one per level ℓ ∈ {1, 4, 7} and seat colour c, fitted on that level's training seat-games in that colour;
- **seat-colour control S_c:** per colour, pooled over the three levels.

**Predictors.** At checkpoint n ∈ {3, 5, 8, 12}, a held-out game is eligible if each of its three Pentobi seats has at least n decisions. Each Pentobi seat with more than n decisions has its decisions n + 1 to the end scored with beliefs frozen after the first n decisions of every Pentobi seat:
- **S:** seat colour only.
- **Population:** (1/3) Σ_ℓ p_{ℓ,c}. The predictor knows the three levels are present, but not where.
- **History:** posterior over the six assignments of levels to the three seats, ∝ ∏_seats ∏_{first n} p_{π(seat),c}. The seat's predictive is its marginal mixture.
- **Wrong history:** the seat gets the marginal posterior of the next Pentobi seat in turn order (another opponent's inferred identity).
- **Oracle:** p_{true ℓ, c}.
- **Independent history** (descriptive): a per-seat posterior without the one-of-each constraint.

**Aggregation** as protocol 9: nats per decision, per-seed means at each checkpoint, the unweighted mean over the four checkpoints, bootstrap over held-out seeds (2,000, `random.Random(611)`, percentiles 49/1949).

**Endpoints:**
- **Primary:** history − population.
- **Required controls:** history − wrong history; history − S.
- **Captured fraction:** (history − population) / (oracle − population), at each checkpoint, as a ratio of per-seed means with a bootstrap interval.
- **Descriptive:** oracle − population, population − S, oracle − S, per checkpoint and by level; independent history.

**Decision rule:**
- **Pass (go to an alternative-move replay for planning value):**
  - the primary's lower bound > 0, and its mean ≥ +0.010;
  - both controls' lower bounds > 0;
  - the captured fraction at checkpoint 5 is at least 0.5 (point estimate), so identification arrives while consequential moves remain.
- **Partial:** all three lower bounds > 0, but the mean or the captured fraction falls short. Reported; the next step is the user's decision.
- **Fail:** any of the three lower bounds ≤ 0.

Code: `blokee-pentobi` mode `pentobi-mixed`, and `ml/v6_mixed_identification.py`. Results: `research_paper/v6_mixed_identification_mac/`.

**Result (2026-12-16): pass.**
- **Primary:** history − population +0.041 [+0.035, +0.048].
- **Controls:** history − wrong history +0.307; history − seat colour +0.069.
- **Captured fraction:** 0.72 [0.67, 0.78] after 5 moves (0.42 / 0.72 / 0.77 / 0.93 at 3 / 5 / 8 / 12).
- **By level:** the gain comes from L1 (+0.073) and L7 (+0.087); L4 is close to the table's average (−0.041).
- **Games:** 2,400, with 0 rule failures.
- **Next (preregistered):** an alternative-move replay for planning value.

[Protocol-10 results](../research_paper/v6_mixed_identification_mac/README.md)

## Does identification change the right move? (protocol 10, stage B pilot, planned 2026-12-16)

Written and committed before any pilot decision was planned or replayed. **A pilot, not a test:** it measures what the power calculation needs, and its gains are reported only as pilot estimates. The overnight run will be preregistered separately, on positions not used here.

**Decision.** The Blokee seat's sixth own move (own move index 5) in the archived protocol-10 games, at the archived position. Beliefs use exactly the first five placements of every opponent seat. Positions: the first 32 held-out seeds (seed mod 3 = 2: 156,000,002–156,000,095), all four rotations, so 128 scheduled decisions. Decisions that are forced or have one candidate count as agreements.

**Models.** The 12 protocol-10 seat-aware level models (L1/L4/L7 × colour), fitted on the training seeds only and exported as engine prior models (`ml/v6_stage_b_models.py`). The engine's scoring matches the Python fit to 1e-14.

**Planners** (`engine-rs/examples/v6_stage_b_plan.rs`, `ml/v6_stage_b.py`). Four common candidates: the top four of a `configs/v5.2.json` search at budget 300 (the archived Blokee's config). Each candidate is simulated to the end under all six assignments of the level models to the opponent seats, 512 draws each. The Blokee seat plays v5.2's prior model. Draws share common random numbers across candidates and assignments. One table, three weightings:
- **Population:** uniform over the six assignments.
- **History:** the posterior over assignments from the first five placements.
- **Oracle:** the true assignment.

Each planner plays the candidate with the largest weighted mean margin.

**Real continuations** (`blokee-pentobi --mode continue`). For each decision where the three planners do not all agree, every distinct chosen move is played out against real Pentobi 31.0:
- the true L1/L4/L7 seats, each in its own process, book on;
- the Blokee seat is v5.2 at budget 300;
- four reps per move. Rep r uses the same Pentobi and Blokee seeds for every move. The same job reruns identically, so the pairing is exact.

The first 8 disagreeing decisions are extended to 16 reps. Margin = Blokee's final score minus the others' mean.

**Endpoints (pilot estimates):**
- unconditional gain per scheduled decision (agreements count 0) for history − population, oracle − population and oracle − history, bootstrapped over seed blocks (2,000, `random.Random(611)`);
- disagreement rates and conditional gains.

**Measurements for the power calculation:**
- planning stability: each planner's choice from even versus odd draws;
- continuation time;
- within-position variance of paired differences (from 4 reps; from 16 on the subset) and between-position variance of conditional effects.

**Secondary (planning only, no continuations):** disagreement rates at own move indices 3–9 (Blokee's 4th–10th moves), with beliefs from the first n placements at index n.

**Compute.** Up to one hour of Mac time, excluding implementation.

**Then:** choose positions × continuations to minimise the standard error within an 8–10-hour overnight budget, and preregister the full run. Positions beyond the 168 remaining held-out seeds would need new protocol-10 games.

**Pilot result (2026-12-17): inconclusive; stage B closed.**
- **Real Pentobi**, per scheduled decision:
  - history − population −0.19 [−0.53, +0.16];
  - oracle − population −0.41 [−0.93, +0.04].
- **Disagreement and noise:** planners disagree on 12–21% of decisions. The paired SD is about 11 points per continuation, and pairing barely helps.
- **The simulator's estimate** (choose on half the draws, score on the other half under the truth; not a bound on real opponents):
  - history − population +0.026 [+0.003, +0.053] at 4,096 draws; +0.038 with 8 candidates;
  - history and oracle choose the same move on 125 of 128 decisions, though history's seating is fully right on only 87 (68%): the move is insensitive to seating.
  - Own moves 7–10 (Paul's rescoring of the 512-draw tables): −0.007 [−0.033, +0.016].
- **Power:** an overnight run detects about 0.08 points per decision. About 80 hours would be needed at +0.026.
- **Verdict (Paul): identification demonstrated, planning benefit unproven, further testing uneconomical.** Stage B closed.
- **Next v6 question (Paul):** before identifying a new population, show that perfect knowledge of those opponents meaningfully changes the best move.

[Pilot results](../research_paper/v6_stage_b_pilot_mac/README.md)
