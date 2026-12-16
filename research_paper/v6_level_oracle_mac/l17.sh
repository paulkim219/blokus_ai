#!/bin/bash
cd /Users/paulkim/.codex/worktrees/opponent-replay/Blokee
T=tmp/v6-pentobi
L="ladder-L1-vs-L2 ladder-L2-vs-L1 ladder-L2-vs-L3 ladder-L3-vs-L2 ladder-L3-vs-L4 ladder-L4-vs-L3 ladder-L4-vs-L5 ladder-L5-vs-L4 ladder-L5-vs-L6 ladder-L6-vs-L5 ladder-L6-vs-L7 ladder-L7-vs-L6"
F=""; for l in $L; do F="$F $T/all/$l.moves.jsonl"; done
echo "$(date '+%F %T') dump start (code $(git rev-parse --short HEAD))" >> $T/l17.log
engine-rs/target/release/examples/n11_features 12 $T/d17 $F >> $T/l17.log 2>&1 || { echo "dump failed" >> $T/l17.log; exit 1; }
echo "$(date '+%F %T') fit start" >> $T/l17.log
python3 ml/v6_level_oracle.py $T/d17 $T/l17.json $L > $T/l17-fit.log 2>&1 || { echo "fit failed" >> $T/l17.log; exit 1; }
echo "$(date '+%F %T') L17 DONE" >> $T/l17.log
