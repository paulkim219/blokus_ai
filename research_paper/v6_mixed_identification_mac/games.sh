#!/bin/bash
cd /Users/paulkim/.codex/worktrees/opponent-replay/Blokee
T=tmp/v6-mixed
echo "$(date '+%F %T') games start (code $(cat $T/bin/COMMIT))" >> $T/chain.log
$T/bin/blokee-pentobi --mode pentobi-mixed --mixed-levels 1,4,7 --blokee engine-rs/configs/v5.2.json \
  --seeds 600 --seed-base 156000000 --budget 300 --threads 8 \
  --out $T/games.jsonl --moves-out $T/games.moves.jsonl > $T/games.log 2>&1 || { echo "games failed" >> $T/chain.log; exit 1; }
echo "$(date '+%F %T') GAMES DONE" >> $T/chain.log
