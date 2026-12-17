#!/bin/bash
set -e
cd /Users/paulkim/.codex/worktrees/opponent-replay/Blokee
T=tmp/v6-stageb; P=$T/pilot
log() { echo "$(date '+%F %T') $*" >> $P/chain.log; }
log "pilot start (code $(cat $T/bin/COMMIT))"
python3 ml/v6_stage_b.py select tmp/v6-mixed/games.moves.jsonl 0 32 $P/games.txt >> $P/chain.log
$T/bin/v6_stage_b_plan 10 $T/models.json tmp/v6-mixed/games.moves.jsonl $P/games.txt 5 5 4 512 300 $P/plan-m5.jsonl 2> $P/plan-m5.log
log "primary planning done"
python3 ml/v6_stage_b.py jobs $P/plan-m5.jsonl 0 4 $P/jobs-r0-4.jsonl >> $P/chain.log
$T/bin/blokee-pentobi --mode continue --blokee engine-rs/configs/v5.2.json --budget 300 --threads 10 \
  --jobs $P/jobs-r0-4.jsonl --out $P/results.jsonl > $P/cont-r0-4.log 2>&1
log "continuations reps 0-3 done"
python3 ml/v6_stage_b.py jobs $P/plan-m5.jsonl 4 16 $P/jobs-r4-16.jsonl --first-decisions 8 >> $P/chain.log
$T/bin/blokee-pentobi --mode continue --blokee engine-rs/configs/v5.2.json --budget 300 --threads 10 \
  --jobs $P/jobs-r4-16.jsonl --out $P/results.jsonl > $P/cont-r4-16.log 2>&1
log "extended subset done"
for m in 3 4 6 7 8 9; do
  $T/bin/v6_stage_b_plan 10 $T/models.json tmp/v6-mixed/games.moves.jsonl $P/games.txt $m $m 4 512 300 $P/plan-m$m.jsonl 2> $P/plan-m$m.log
done
log "secondary planning done"
python3 ml/v6_stage_b.py analyse $P/plan-m5.jsonl $P/results.jsonl $P/readout.json --secondary $P/plan-m3.jsonl $P/plan-m4.jsonl $P/plan-m6.jsonl $P/plan-m7.jsonl $P/plan-m8.jsonl $P/plan-m9.jsonl --budget-hours 9 --threads 10 > $P/analyse.log 2>&1
log "PILOT DONE"
