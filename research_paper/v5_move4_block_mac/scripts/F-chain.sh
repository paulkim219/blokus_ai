#!/usr/bin/env bash
set -u
cd /Users/paulkim/Blokee-move4
export ORT_DYLIB_PATH=/Users/paulkim/Blokee-hybrid/tmp/mac/ort-venv/lib/python3.12/site-packages/onnxruntime/capi/libonnxruntime.1.31.1.dylib
L=tmp/m4b/F-chain.log
log() { echo "$(date '+%F %T') $*" >> $L; }
log "waiting for F control (pid 80687)"
while kill -0 80687 2>/dev/null; do sleep 30; done
n=$(wc -l < tmp/m4b/games/F-control.jsonl)
[ "$n" -eq 1600 ] || { log "F control has $n games, not 1600; stopping"; exit 1; }
# Threads: the dev chain may still be running on 6.
T=8; pgrep -f dev-chain.sh > /dev/null || T=14
log "F probe start ($T threads)"
engine-rs/target-ort/release/examples/m4b_probe tmp/m4b/configs/control.json 0.3 1.0 tmp/m4b/games/F-control.moves.jsonl tmp/m4b/probe/F-probe.jsonl $T > tmp/m4b/probe/F-probe.log 2>&1 || { log "F probe failed"; exit 1; }
python3 -I engine-rs/scripts/m4b_readout.py rates tmp/m4b/probe/F-probe.jsonl > tmp/m4b/probe/F-rates.json
python3 -I -c "import json,sys; r=json.load(open('tmp/m4b/probe/F-rates.json'))['reproduction']; sys.exit(0 if r['all_reproduced'] and r['ok']==1600 else 1)" || { log "F PROBE DID NOT REPRODUCE THE CONTROL; stopping"; exit 1; }
python3 -I engine-rs/scripts/m4b_readout.py only tmp/m4b/probe/F-probe.jsonl 0.3 1.0 tmp/m4b/probe/F.only
log "F probe done: all 1600 reproduced; $(wc -l < tmp/m4b/probe/F.only) switched games"
T=8; pgrep -f dev-chain.sh > /dev/null || T=14
log "F arm start ($T threads)"
bash tmp/m4b/play.sh arm F-arm 400 108700000 $T tmp/m4b/probe/F.only > tmp/m4b/F-arm.log 2>&1 || { log "F arm failed"; exit 1; }
log "F arm done ($(wc -l < tmp/m4b/games/F-arm.jsonl) games)"
python3 -I engine-rs/scripts/m4b_readout.py screen tmp/m4b/probe/F-probe.jsonl 0.3 1.0 tmp/m4b/games/F-control.moves.jsonl tmp/m4b/games/F-arm.moves.jsonl > tmp/m4b/F-screen.json 2>> $L || { log "F read-out failed"; exit 1; }
log "F CHAIN DONE"
