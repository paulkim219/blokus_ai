#!/bin/bash
cd /Users/paulkim/.codex/worktrees/opponent-replay/Blokee
for B in 300 2000; do
  echo "$(date '+%F %T') b$B start" >> tmp/v6-pentobi/a2.log
  engine-rs/target/release/examples/v6_search_features 12 engine-rs/configs/v5.2.json $B tmp/v6-pentobi/b$B tmp/v6-pentobi/records/ladder-L5-vs-L6.moves.jsonl tmp/v6-pentobi/records/ladder-L6-vs-L5.moves.jsonl tmp/v6-pentobi/records/ladder-L6-vs-L7.moves.jsonl tmp/v6-pentobi/records/ladder-L7-vs-L6.moves.jsonl > tmp/v6-pentobi/b$B.extract.log 2>&1 || { echo "b$B failed" >> tmp/v6-pentobi/a2.log; exit 1; }
  echo "$(date '+%F %T') b$B done" >> tmp/v6-pentobi/a2.log
done
echo "EXTRACT DONE" >> tmp/v6-pentobi/a2.log
