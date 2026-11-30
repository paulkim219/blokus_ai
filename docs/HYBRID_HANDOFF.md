# Hybrid line: handoff for a session on the PC

> **After a Windows reboot, relaunch the queue (one line, from `~/Blokee-hybrid` in WSL):**
> `tmux new-session -d -s queue "bash engine-rs/scripts/hybrid-queue.sh; exec bash"`
> Then `cat tmp/queue/SUMMARY.txt`. Finished steps are skipped; matches resume seed by seed.

Written 2026-11-25 so that a Claude Code session started **on the PC** (WSL2 Ubuntu, `~/Blokee-hybrid`), with
no Mac and no memory of earlier conversations, can carry the hybrid CPU+GPU work on. Paul asked for this:
"for all the future work related to this, also upload a plan to github so that the PC can take over when
this Mac is not connected to the same internet". The operating detail (status commands, restarts, memory) is
in `docs/HYBRID_PC_RUNBOOK.md`; read both.

## Read first

1. `research_paper/v5_hybrid_cpu_gpu_plan.md`: the plan (stages H0–H6, fairness, the GPU-share idea in §4b).
2. `research_paper/v5_hybrid_preregistered.md`: every stage's gates, written before its measurements.
3. `research_paper/v5_hybrid_results.md`: what has been measured (H0, H1, and H2 once it finishes).
4. `engine-rs/README.md`, "Native-only extensions" → "Network v3": the engine's network options.
5. `docs/BENCHMARK.md`: the Pentobi benchmark and tiers (turbo = Pentobi level 6 time, pro = level 7).

## Standing rules (Paul's)

- **Model.** Opus (Claude Opus 5.5) writes the code and runs the experiments.
- **Paul decides.** Start, pause or resume runs only when Paul says (H2 is approved and running). Every stage after
  H2 needs his go-ahead. **Paul names versions**: never create a named config in `engine-rs/configs`; working
  configs live under `tmp/`.
- **Equal wall time** per move on the named machine is the comparison standard; report CPU and GPU cost too.
- **Preregister before any match**: gates, arms, seeds and N committed before the first game; development probes
  are listed in the prereg; no gate changes after a result is read. **Report nulls as nulls**, failures as failures.
- **Pentobi is GPL.** Use `~/src/pentobi-build/pentobi_gtp/pentobi-gtp` only as a subprocess. Never read, copy or
  translate its source, constants or tables; never build or edit in `~/src/pentobi*`.
- **Hands off:** `~/Blokee`, `~/Blokee-v6-discovery`, `~/Blokee-v6-replay` (read-only; copying data out is fine) and
  `~/Blokee/ml/.venv-torch`. Use `ml/.venv-hybrid` (`~/.local/bin/uv pip install --python ml/.venv-hybrid/bin/python …`).
- **Git.** Work on `hybrid-h2` (later stages: a new `hybrid-hN` branch from the previous one). Commit with the trailer
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Paul approved pushing the `hybrid-*` branches to GitHub
  for this work (`git push github hybrid-hN`): no other branches, no force pushes, no data, checkpoints or ONNX
  files (all under the git-ignored `tmp/` and `ml/data/`), and no LAN addresses or secrets in committed files.

## Where things stand (2026-11-30)

**Paul's goal (2026-11-30): a pro model that beats Pentobi level 7 by a wide margin**, so that ultra can be expected at
Pentobi's top level. Ultra itself is on hold.

| Stage | State | Where |
|---|---|---|
| H0, H1 | done; every gate passed | results "H0", "H1" |
| H2 | done: T-R100 +2.57 [+2.03, +3.16] vs `v5.3-turbo`; P-RI +2.09 [+1.58, +2.58] vs `v5.3-pro` | results "H2" |
| Naming | **`v5.5e-turbo`, `v5.5e-pro`** (Paul, 2026-11-30); network `engine-rs/models/v5.5e-net.fp32.onnx`; reference machine the PC; not in the app | `docs/V5_TRACKER.md`, results "Naming" |
| **The queue** (`engine-rs/scripts/hybrid-queue.sh`, tmux `queue`) | running stage by stage; `tmp/queue/SUMMARY.txt` | prereg "H2b" and "The hybrid queue after H2b" |

**The queue, in order** (each stage resumable; estimated PC hours):

| # | Stage | Script | Hours | Automated? |
|---|---|---|---:|---|
| 0 | H2b: the network at nano (L1), lite (L3), base (L5); naming identity | `h2b-chain.sh` | 3–5 | yes |
| 0b | H2c: R100 at nano (L1) and lite (L3) with a secant calibration (Paul, 2026-11-30) | `h2c-chain.sh` | ≈ 1–3 | yes |
| 1 | Pro blend arm P-R100I vs `v5.5e-pro` | `pblend-chain.sh` | ≈ 9 (screen) + 20 (confirmation if it clears) | yes |
| 2 | Benchmark on the PC: best pro at L7/L8, `v5.5e-turbo` at L6/L7 | `bench-chain.sh` | ≈ 8–16 | yes |
| 3 | H3a: network value at interior nodes, pro first, then turbo | `h3a-chain.sh` | ≈ 12 + 20 + 7 (pro) + 3 (turbo) | yes, after its build and identity gates |
| 4 | H4: expert iteration aimed at pro (≤ 5 days) | `h4-chain.sh` | ≈ 70 | yes |
| 5 | H5b: GPU-share mixes | `h5b-chain.sh` (stub) | — | **no: stops for session work** |

The best pro so far is in `tmp/queue/best-pro.json` (starts as `v5.5e-pro`); every new best pro is benchmarked at
L7/L8 on the same fixed seeds and becomes the next pro stage's control. A passing arm is only a **candidate**: Paul names
versions.

The H1 data (`tmp/h1/data`, `tmp/h1/cache`) and checkpoints exist only on the PC (git-ignored).

## Resume after a Windows restart

Windows has restarted at night (about 04:40) more than once; nothing restarts by itself. Open the Ubuntu terminal (or a
Claude Code session in WSL) and:

```bash
cd ~/Blokee-hybrid
git status -sb                    # expect: on hybrid-h2b
tmux ls                           # "no server running": everything stopped
cat tmp/queue/SUMMARY.txt; tail -5 tmp/queue/queue.log
tmux new-session -d -s queue "bash engine-rs/scripts/hybrid-queue.sh; exec bash"
```

The queue skips finished stages (`tmp/queue/<stage>.done`); the running stage's chain skips finished steps and its
matches resume seed by seed. Mention interruptions in the write-up (each chain's `chain.log` shows them).

## When a queue stage finishes

Each stage writes its read-out to `tmp/<stage>/SUMMARY.txt` and its section of `research_paper/v5_hybrid_results.md`,
commits locally, and the queue tries `git push github <branch>`. If the push is refused, leave the commits local and tell
the coordinator or Paul. Then report to Paul (below). A stage that FAILED names its step in its summary: read
`tmp/<stage>/steps/<step>.log`, fix, and relaunch the queue.

## Ranked next experiments (after H2b), with rough costs

All approved by Paul on 2026-11-30 and queued in this order (the stage preregs are in force):

1. **Pro blend arm** P-R100I (root blend 1.0 + interior) vs `v5.5e-pro`: turbo preferred blend 1.0; cheap (config only),
   ≈ 9 h for the screen, ≈ 20 h more if it clears.
2. **Benchmark on the PC** of the best pro (L7/L8) and `v5.5e-turbo` (L6/L7): the yardstick for Paul's goal; ≈ 8 h per pro.
3. **H3a, network value at interior nodes**: H1-G3 showed the network predicts outcomes far better than the search's own
   value (R² 0.671 vs 0.534), so the value is the largest untested lever; built here (`interiorValueVisits`); pro ≈ 12 h
   screen + 20 h confirmation, turbo ≈ 3 h.
4. **H4, expert iteration**: arm A overfit after 17k steps (H1), so more and better data should help; ≈ 3 days (budget ≤ 5).
5. **H5b, GPU share** (plan §4b): product work, last.

## What is not built (session work)

- **H3b, asynchronous batching and multithreading.** Pro could afford a lower interior T only with batching (T = 512 was
  43.6 calls per move, over the synchronous budget). To build: an evaluation queue shared by search threads; a "pending"
  state per node with WU-UCT-style counting of in-flight evaluations in selection; a batching evaluator thread (fixed
  batch sizes to avoid cuDNN's per-shape warm-up; CUDA graphs were 0.5 ms vs 1.2 ms at batch 1 in H0); multithreaded
  search (tracker N12) with a CPU-only control at the same thread count. Then a prereg (T, batch size, threads; equal
  wall time; pro first) and a chain like `h3a-chain.sh`, added to `hybrid-queue.sh`'s stage list.
- **H5b.** Mix settings per tier (Light / Balanced / Heavy: fewer iterations with the network at larger or smaller T),
  the calibration that lowers iterations until a mix is no stronger than the CPU-only tier (a search over iteration
  counts with matches; its cost must be estimated first), non-inferiority at −0.5 on 800 fresh seeds, and an Auto
  calibration in the engine (time CPU iterations and GPU calls at a few batch sizes on first use, pick the fastest mix).
  The app part (`onnxruntime-web`, H5) needs the Mac.
- **H5 (the browser)** and **H6 (the v5.5 decision)**: Mac work and Paul's decision.

## Ultra: costed proposal (ON HOLD by Paul, 2026-11-30)

Paul: "with a strong pro model I am confident that that will translate to a good ultra model". Kept for when he wants it.
Design: H2's, on `v5.2-ultra` (17 s/move on the Mac, ≈ 1.2M iterations) plus the network (root prior 1.0 and the
interior prior at a T giving ≈ 40 calls per move), equal wall time, against Pentobi **level 8** (Paul's preference on
2026-11-23) or level 9. Memory per game: an ultra tree peaks near 8–11 GB (round 8: largest tree 8.35 GB, peak RSS 10.8 GB)
plus three Pentobi processes (0.61 GB each at L8, 2.03 GB at L9): ≈ 12.5 GB at L8, ≈ 17 GB at L9.

| Option | Where | Games at once | N (screen) | Hours (screen, control + arm) | Confirmation (300 seeds) |
|---|---|---:|---|---:|---:|
| (a) L8 | Mac, CPU `ort` backend (one thread; ≈ 3–4 ms per call, 40 calls ≈ 1% of the move) | 3 (≈ 38 GB) | 100 seeds × 4 | ≈ 40 (8.5 min per game) | ≈ 115 |
| (a) L9 | Mac, CPU `ort` | 2 (≈ 34 GB) | 100 seeds × 4 | ≈ 155 (23 min per game) | ≈ 460 |
| (b) L8 | PC, CUDA, after Paul raises WSL `memory=` to ≈ 26 GB (the PC has 31 GB) | 2 | 100 seeds × 4 | ≈ 57 | ≈ 170 |
| (b) at today's 15 GB | PC | 1 (only if ≥ 13 GB free) | 100 seeds × 4 | ≈ 113 | ≈ 340 |

A memory guard must refuse to start unless `free` shows enough for one ultra game plus three Pentobi processes.

## Seeds

Used: H1 105,100,000–105,401,513; H2 105,490,000, 105,500,000–299, 105,590,000, 105,600,000–299,
105,700,000–799, 105,800,000–799; H2b 106,000,000–106,600,799 (see its prereg); the queue 106,700,000–107,510,799 (see
"The hybrid queue after H2b"); H2c 107,600,000–107,640,799. Next free: 107,700,000 and up (check first). Reserved: 110,000,000–110,299,999 (squeeze benchmark). Before choosing new
blocks, grep `research_paper/*prereg*`, `docs/V5_TRACKER.md` and `docs/BENCHMARK.md`; 106,000,000 and up looked
free on 2026-11-25.

## GitHub access from the PC

Remotes: `origin` (the PC's bare repo `~/blokee-hybrid.git`) and `github` (`https://github.com/paulkim219/blokus_ai.git`).
Since 2026-11-30 the PC has GitHub credentials (it pushed `a0bc09b`). Paul approved pushing the `hybrid-*` branches.
The chains' end-of-stage `git push github <branch>` may still be refused for a given session; if so, leave the commits
local and say so (the coordinator or Paul pushes). Never force-push; never push other branches, data or checkpoints.

## How to report to Paul

Commit the results (the chains do this), push the `hybrid-*` branch to GitHub, and send Paul a short
summary: what ran, each gate or screen with its number and pass/fail (nulls as nulls), deviations, and the
decision that is now his. Keep the write-ups in `research_paper/v5_hybrid_results.md` factual and dated.
