#!/usr/bin/env bash
# v5.6 M11g (research_paper/v56_m11g_adaptive_game_preregistered.md): the adaptive stop rule (time.adaptiveStop z 65) vs
# v5.5e-pro in games, 3,200 seeds x 4 rotations, Pentobi L7, the Mac alone. Seeds 108,600,000-799 reuse M7c's control
# games (adaptive arm only); 108,600,800-3,199 in 24 blocks of 100 with both arms (order alternating by block).
# No deadline, no interim reads. Resumable (tmp/mac-m11g/steps).
# usage (repo root): ORT_DYLIB_PATH=<libonnxruntime.dylib> nohup caffeinate -i -s bash engine-rs/scripts/mac-m11g-chain.sh >> tmp/mac-m11g/night.log 2>&1 &
set -u
cd "$(git rev-parse --show-toplevel)"
H=tmp/mac-m11g
[ -n "${ORT_DYLIB_PATH:-}" ] || { echo "set ORT_DYLIB_PATH"; exit 1; }
MAC_ORT=$ORT_DYLIB_PATH
source engine-rs/scripts/hq_lib.sh 2>/dev/null
export ORT_DYLIB_PATH=$MAC_ORT
P=/Users/paulkim/Blokee-hybrid/tmp/mac/ort-venv/bin/python
SMI=true
log "chain start ($(git rev-parse --short HEAD)) on the Mac"
check() {
  cmp $H/configs/control.json tmp/mac-m7c/configs/control.json
  shasum -a 256 engine-rs/models/v5.5e-net.fp32.onnx $H/bin/blokee-pentobi $H/configs/*.json tmp/mac-m7c/games/confirm-pro-control.jsonl
}
step check-before check
# Wait for any running Pentobi labelling (M11b follow-up) so games run on a quiet machine.
while pgrep -f m11_pentobi > /dev/null; do sleep 60; done
# Identity: this binary with the control config replays M7c's control games on seed 108,600,000 move for move (4/4).
identity() {
  play identity pro control 1 108600000 7 4 && $P - <<'PY'
import json
def moves(p): return {(d["seed"], d["seat"]): d["moves"] for d in map(json.loads, open(p)) if d["seed"] == 108600000}
a, b = moves("tmp/mac-m7c/games/confirm-pro-control.moves.jsonl"), moves("tmp/mac-m11g/games/identity-pro-control.moves.jsonl")
assert len(b) == 4 and all(a[k] == b[k] for k in b), "control identity failed"
print("control identity 4/4")
PY
}
step identity-control identity
step reuse-adaptive play reuse pro adaptive 800 108600000 7 10
for k in $(seq 0 23); do
  base=$((108600800 + 100 * k))
  if [ $((k % 2)) -eq 0 ]; then order="control adaptive"; else order="adaptive control"; fi
  for arm in $order; do step new$k-$arm play new$k pro $arm 100 $base 7 10; done
done
step check-after check
$P engine-rs/scripts/m11g_read.py $H > $S/read.log 2>&1 && log "read done (see $S/read.log)" || log "read FAILED (see $S/read.log)"
log "mac M11g DONE"
