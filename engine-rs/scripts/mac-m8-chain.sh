#!/usr/bin/env bash
# v5.6 M8 (research_paper/v56_m8_time_rate_preregistered.md): points per change in search budget at pro. P-2X (iterationScale x2)
# on M7c's 800 control seeds 108,600,000-799, then P-HALF (x0.5) in complete 100-seed blocks from 108,600,000 until 10:00 CT.
# Pentobi L7, network on the Mac's CPU, the Mac alone. Resumable (tmp/mac-m8/steps).
# usage (repo root): ORT_DYLIB_PATH=<libonnxruntime.dylib> nohup caffeinate -i -s bash engine-rs/scripts/mac-m8-chain.sh >> tmp/mac-m8/night.log 2>&1 &
set -u
cd "$(git rev-parse --show-toplevel)"
H=tmp/mac-m8
[ -n "${ORT_DYLIB_PATH:-}" ] || { echo "set ORT_DYLIB_PATH"; exit 1; }
MAC_ORT=$ORT_DYLIB_PATH
source engine-rs/scripts/hq_lib.sh 2>/dev/null  # also sources the PC's Linux h0-env.sh, which resets ORT_DYLIB_PATH
export ORT_DYLIB_PATH=$MAC_ORT
P=/Users/paulkim/Blokee-hybrid/tmp/mac/ort-venv/bin/python
SMI=true
DEADLINE=$(date -j -f "%Y-%m-%d %H:%M" "2026-12-18 10:00" +%s)
BLOCK_MIN=45   # a P-HALF block starts only if this many minutes remain
log "chain start ($(git rev-parse --short HEAD)) on the Mac"
check() {
  cmp $H/configs/control.json tmp/mac-m7c/configs/control.json
  shasum -a 256 engine-rs/models/v5.5e-net.fp32.onnx $H/bin/blokee-pentobi $H/configs/*.json $H/games/confirm-pro-control.jsonl
}
step check-before check
( while [ $(date +%s) -lt $DEADLINE ]; do sleep 60; kill -0 $$ 2>/dev/null || exit 0; done
  touch $H/DEADLINE; log "deadline 10:00 reached: stopping games"; pkill -f "$H/bin/blokee-pentobi"; sleep 2; pkill -x pentobi-gtp ) &
step smoke-P-2X play smoke pro P-2X 1 108580000 7 4
step m8-P-2X play m8 pro P-2X 800 108600000 7 10
for k in 0 1 2 3 4 5 6 7; do
  [ -f $S/half$k-P-HALF.done ] && continue
  if [ -f $H/DEADLINE ] || [ $(( $(date +%s) + BLOCK_MIN * 60 )) -gt $DEADLINE ]; then log "P-HALF stops before block $k (deadline)"; break; fi
  step half$k-P-HALF play half$k pro P-HALF 100 $((108600000 + 100 * k)) 7 10
done
step check-after check
$P engine-rs/scripts/m8_read.py $H > $S/read.log 2>&1 && log "read done (see $S/read.log)" || log "read FAILED (see $S/read.log)"
log "mac M8 DONE"
