#!/bin/bash
# v5.6 M11 batch: m9_check (control vs candidate) on the development set for each candidate config, one after another.
set -u
cd "$(dirname "$0")/../.."
export ORT_DYLIB_PATH=/Users/paulkim/Blokee-hybrid/tmp/mac/ort-venv/lib/python3.12/site-packages/onnxruntime/capi/libonnxruntime.1.31.1.dylib
M=tmp/mac-m11; LO=${LO:-108600000}; HI=${HI:-108600050}; SET=${SET:-dev}
for c in "$@"; do
  [ -s $M/$SET-$c.jsonl ] && grep -q "200/200" $M/$SET-$c.log 2>/dev/null && { echo "skip $c"; continue; }
  echo "$(date +%H:%M) start $c" >> $M/batch.log
  caffeinate -i $M/m9_check 10 tmp/mac-m9b/configs/control.json $M/configs/$c.json tmp/mac-m7c/games/confirm-pro-control.moves.jsonl $LO $HI $M/$SET-$c.jsonl > $M/$SET-$c.log 2>&1 || echo "$(date +%H:%M) FAILED $c" >> $M/batch.log
  echo "$(date +%H:%M) done $c" >> $M/batch.log
done
echo "$(date +%H:%M) BATCH DONE" >> $M/batch.log
