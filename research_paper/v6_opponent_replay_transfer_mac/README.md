# Held-out opponent transfer on Mac, December 15, 2026

The correct population mixture accounts for an estimated **+0.025 points per scheduled decision** with the full planning budget. Giving the planner the actual policies by seat adds **+0.100**. This comparison measures the value of privileged information in simulation. Whether an observer can recover that value from play remains open.

## Paired results at 128 planning draws

Each planner can play its own outside nominee or any move on the common native shortlist. Confidence intervals use 2,000 bootstrap draws of the 128 whole seed blocks. All 512 scheduled decisions contribute, including 22 with fewer than two options.

| Comparison | Mean margin gain | 95% interval | Changed decisions |
| --- | ---: | ---: | ---: |
| Frozen observer vs original generic | −0.0476 | [−0.1050, +0.0085] | 138 |
| Correct vs cyclically reassigned history | −0.0057 | [−0.0631, +0.0538] | 112 |
| Oracle vs original generic | +0.1253 | [+0.0675, +0.1858] | 166 |
| Correct mixture vs original generic | +0.0250 | [−0.0374, +0.0909] | 146 |
| Oracle vs correct mixture | +0.1002 | [+0.0452, +0.1568] | 136 |
| Frozen observer vs correct mixture | −0.0726 | [−0.1405, −0.0084] | 157 |

The frozen observer lost 0.1014 nats per eligible opponent action across 12,484 predictions against its original generic prior. The correct mixture arm was added after reading the original transfer result. This is a paired diagnostic using the same seeds. Confirmation requires fresh seeds and opponents.

The new generic planner knows the three held-out generators and their uniform frequencies. It draws one independent type for each opposing seat per continuation and keeps that draw for the continuation. It has no posterior, actual lineup or access to future actions. The oracle knows the realized lineup and seat assignments. Its advantage therefore includes knowing which types were drawn as well as where they sit. A future control could reveal only the realized multiset of types and randomize their assignment to seats.

The fixed native shortlist gives +0.0191 [−0.0376, +0.0778] for the mixture and +0.0880 [+0.0363, +0.1429] for the oracle above it. In the [original league](https://github.com/paulkim219/blokus_ai/blob/275da47521ab241ca1b842b4f52a7134bac55b2d/research_paper/v6_opponent_replay_followup_pc/pilot/summary.json), the corresponding oracle gains above the correct population were +0.0624 on the fixed list and +0.0758 with each planner’s own nominee. Those estimates were imprecise and used different positions.

## Planning budget matters

At 32 draws with each planner’s own nominee, the mixture gained +0.1212 [+0.0411, +0.2078] over the original generic. Oracle minus mixture was −0.0221 [−0.0940, +0.0481]. The paired change in that latter contrast from 32 to 128 draws was +0.1223 [+0.0353, +0.2078]. This is an exploratory interaction, with the lower budget nested in the higher one. A deployable system would need to cover its extra computation under the clock.

## Reproduction and provenance

Run from the repository root. The first command reads both archives without rebuilding. The second reruns the new six-arm diagnostic. The original five-arm path remains available by omitting the population option.

```sh
python3 -B research_paper/v6_opponent_replay_transfer_mac/verify.py
python3 engine-rs/scripts/v6_opponent_replay.py --transfer --population --workers 2
```

The frozen and population folders each include the original manifest, summary and losslessly compressed records. One line of blocks.jsonl.gz contains one complete four-rotation array in ascending seed order. The verifier checks every saved result, the shared candidate values for all original arms and the additive decomposition on each decision. The new nominee expanded the combined pool on 98 decisions. Compare the native shortlist or each planner’s own nominee across screens. The extended combined pool has different eligibility.

Both manifests report the base checkout cee871ea. The population run used the added source changes in this worktree before committing. Its manifest records the new binary digest and protocol 4. Source digests accompany this report. Both runs used the [frozen Mac CPU protocol](../../docs/V6_OPPONENT_REPLAY.md), two workers, a v5.2 Pro generator at budget 300, 16 nomination samples and 64 independent terminal scoring samples. The experiment uses fitted policies, including an imitation of Pentobi L7. It does not measure full-match strength or latency.
