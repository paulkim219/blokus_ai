#!/bin/bash
# M11b night chain (research_paper/v56_m11_pentobi_reference_preregistered.md). Labels stop at 10:00 CT 2026-12-19.
set -u
cd /Users/paulkim/Blokee-v56
export ORT_DYLIB_PATH=/Users/paulkim/Blokee-hybrid/tmp/mac/ort-venv/lib/python3.12/site-packages/onnxruntime/capi/libonnxruntime.1.31.1.dylib
M=tmp/mac-m11; L=$M/night.log
PENTOBI=$HOME/src/pentobi-build/pentobi_gtp/pentobi-gtp; BOOK=$HOME/src/pentobi/opening_books/book_classic.blksgf
MOVES=tmp/mac-m7c/games/confirm-pro-control.moves.jsonl
DEADLINE=$(date -j -f "%Y-%m-%d %H:%M:%S" "2026-12-19 10:00:00" +%s)
log() { echo "$(date '+%m-%d %H:%M') $*" >> $L; }
late() { [ "$(date +%s)" -ge "$DEADLINE" ]; }
label() { # set trace lo hi
  late && { log "skip labels $1 (deadline)"; return 1; }
  log "start labels $1"
  $M/m11_pentobi $PENTOBI $BOOK 9 12 $MOVES $2 $3 $4 $M/pentobi-L9-$1.jsonl >> $M/pentobi-L9-$1.log 2>&1 &
  local pid=$!
  while kill -0 $pid 2>/dev/null; do
    if late; then kill $pid; sleep 5; pkill -f "pentobi-gtp --game classic --level 9"; log "DEADLINE: labels $1 stopped"; return 1; fi
    sleep 30
  done
  wait $pid; log "done labels $1 (exit $?)"
}
newset() { # name lo hi
  late && return 1
  log "start trace $1"
  $M/m9_trace 12 tmp/mac-m9b/configs/control.json $MOVES $2 $3 0 $M/$1-trace.jsonl > $M/$1-trace.log 2>&1 || { log "FAILED trace $1"; return 1; }
  log "done trace $1"
  late && return 1
  SET=$1 LO=$2 HI=$3 engine-rs/scripts/mac-m11-batch.sh adaptive-z65 icap-12-3
  log "done checks $1"
}
log "NIGHT START"
caffeinate -i -s -m -w $$ &
engine-rs/scripts/mac-m11-batch.sh adaptive-z65          # set A (dev): z65 engine rule
SET=heldout LO=108600050 HI=108600100 engine-rs/scripts/mac-m11-batch.sh icap-12-3
log "done checks A/B"
label A tmp/mac-m9/dev.jsonl 108600000 108600050 || { log "NIGHT DONE"; exit 0; }
label B tmp/mac-m9/heldout.jsonl 108600050 108600100 || { log "NIGHT DONE"; exit 0; }
for s in "C 108600100 108600150" "D 108600150 108600200" "E 108600200 108600250"; do
  set -- $s
  newset $1 $2 $3 || break
  label $1 $M/$1-trace.jsonl $2 $3 || break
done
log "NIGHT DONE"
