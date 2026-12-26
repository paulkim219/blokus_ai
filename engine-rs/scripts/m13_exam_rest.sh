#!/usr/bin/env bash
# Exam, Mac: the last L8 block (Pro, seeds 133,010,025-049; 5 of 100 games came from the PC), moved here when the PC was needed for other work. Starts when the L7 games are done: one match program at a time. usage (repo root): ORT_DYLIB_PATH=... m13_exam_rest.sh
set -u; cd "$(git rev-parse --show-toplevel)"; H=tmp/m13; log() { echo "$(date '+%F %T') exam rest: $1" >> $H/chain.log; }
until grep -q "exam mac: ALL DONE" $H/chain.log; do pgrep -f 'm13_exam.sh mac' > /dev/null || { sleep 5; grep -q "exam mac: ALL DONE" $H/chain.log || { log "FAILED: the L7 games stopped"; exit 1; }; }; sleep 10; done
nice -n 5 bash engine-rs/scripts/m13-chain.sh night A:8:25:133010025 && log "ALL DONE" || log FAILED
