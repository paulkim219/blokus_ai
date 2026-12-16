#!/bin/bash
cd /Users/paulkim/.codex/worktrees/opponent-replay/Blokee
T=tmp/v6-pentobi
until grep -q "b300 done" $T/a2.log; do grep -q failed $T/a2.log && exit 1; sleep 20; done
echo "$(date '+%F %T') fit b300 start (code $(git rev-parse --short HEAD))" >> $T/a2.log
python3 ml/v6_search_prediction.py $T/d57 $T/b300 $T/a2-b300.json > $T/a2-b300.log 2>&1 || { echo "fit b300 failed" >> $T/a2.log; exit 1; }
echo "$(date '+%F %T') fit b300 done" >> $T/a2.log
until grep -q "EXTRACT DONE" $T/a2.log; do grep -q failed $T/a2.log && exit 1; sleep 20; done
python3 ml/v6_search_prediction.py $T/d57 $T/b2000 $T/a2-b2000.json > $T/a2-b2000.log 2>&1 || { echo "fit b2000 failed" >> $T/a2.log; exit 1; }
echo "$(date '+%F %T') A2 DONE" >> $T/a2.log
