#!/bin/bash
cd /Users/paulkim/Blokee-v56
export ORT_DYLIB_PATH=/Users/paulkim/Blokee-hybrid/tmp/mac/ort-venv/lib/python3.12/site-packages/onnxruntime/capi/libonnxruntime.1.31.1.dylib
T=tmp/v56; R=$T/records
log() { echo "$(date '+%F %T') $*" >> $T/chain.log; }
log "start (code $(git rev-parse --short HEAD))"
for B in 5 34; do
  log "extract b$B start"
  engine-rs/target-ort/release/examples/v56_teacher_features 12 $T/configs/teacher.json $T/configs/search.json $B $T/b$B \
    $R/ladder-L5-vs-L6.moves.jsonl $R/ladder-L6-vs-L5.moves.jsonl $R/ladder-L6-vs-L7.moves.jsonl $R/ladder-L7-vs-L6.moves.jsonl > $T/b$B.extract.log 2>&1 || { log "extract b$B failed"; exit 1; }
  log "fit b$B start"
  python3 ml/v56_teacher_prediction.py $T/d57 $T/b$B $T/readout-b$B.json > $T/fit-b$B.log 2>&1 || { log "fit b$B failed"; exit 1; }
  log "b$B done"
done
log "CHAIN DONE"
