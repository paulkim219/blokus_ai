#!/bin/bash
cd /Users/paulkim/.codex/worktrees/opponent-replay/Blokee
T=tmp/v6-mixed
until grep -q -E "GAMES DONE|games failed" $T/chain.log; do sleep 30; done
grep -q "games failed" $T/chain.log && exit 1
echo "$(date '+%F %T') dump + analysis start (code $(git rev-parse --short HEAD))" >> $T/chain.log
engine-rs/target/release/examples/n11_features 12 $T/d $T/games.moves.jsonl >> $T/chain.log 2>&1 || { echo "dump failed" >> $T/chain.log; exit 1; }
python3 ml/v6_mixed_identification.py $T/d $T/games.moves.jsonl $T/readout.json > $T/analysis.log 2>&1 || { echo "analysis failed" >> $T/chain.log; exit 1; }
echo "$(date '+%F %T') P10 DONE" >> $T/chain.log
