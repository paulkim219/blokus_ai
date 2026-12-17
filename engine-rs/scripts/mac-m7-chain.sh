#!/usr/bin/env bash
# v5.6 M7 (research_paper/v56_m7_late_preregistered.md): late-game network prior at pro. Arms P-L9-NONET, P-L9-RIB (CPU lane,
# while GL trains on the GPU) and GL (late-only search distillation), each against M6's archived v5.5e-pro control games
# on M6's screen seeds, Pentobi L7, network on the Mac's CPU. Stops at 10:00 CT. Resumable (tmp/mac-m7/steps).
# usage (repo root): ORT_DYLIB_PATH=<libonnxruntime.dylib> nohup caffeinate -i -s bash engine-rs/scripts/mac-m7-chain.sh >> tmp/mac-m7/night.log 2>&1 &
set -u
cd "$(git rev-parse --show-toplevel)"
H=tmp/mac-m7
[ -n "${ORT_DYLIB_PATH:-}" ] || { echo "set ORT_DYLIB_PATH"; exit 1; }
MAC_ORT=$ORT_DYLIB_PATH
source engine-rs/scripts/hq_lib.sh 2>/dev/null  # also sources the PC's Linux h0-env.sh, which resets ORT_DYLIB_PATH
export ORT_DYLIB_PATH=$MAC_ORT
HY=/Users/paulkim/Blokee-hybrid
P=$HY/tmp/mac/ort-venv/bin/python
T=/Users/paulkim/Blokee/ml/.venv-torch/bin/python   # torch 2.14.1 with MPS (read-only use of that venv)
PYLIB=$HY/tmp/mac-v56/pylib                          # onnx 1.17.0 for the exporter (side directory)
SMI=true
C=$HY/tmp/mac-m6/cache
M6=$HY/tmp/mac-m6
DEADLINE=$(date -j -f "%Y-%m-%d %H:%M" "2026-12-17 10:00" +%s)
log "chain start ($(git rev-parse --short HEAD)) on the Mac"
reuse_m6() {
  for cfg in control G1 GM; do for ext in jsonl moves.jsonl timing.jsonl; do
    cp $M6/games/screen-pro-$cfg.$ext $G/screen-pro-$cfg.$ext; done; done
  cmp $M6/configs/control.json $H/configs/control.json
}
step reuse-m6 reuse_m6
train_gl() {
  $T ml/torch/train_v3.py --selfplay $C/turbo $C/pro --teacher $C/L7 $C/L8 --expert $H/cache/cache-1-turbo-late $H/cache/cache-1-pro-late \
    --expert-total-share 0.1829 --init $M6/init/h1-A.pt --steps 15000 --name m7-gl --out $H/train --device mps
}
export_gl() {
  PYTHONPATH=$PYLIB $T ml/torch/onnx_export_v3.py --checkpoint $H/train/m7-gl.pt --out $H/onnx/m7-gl && ls -la $H/onnx/m7-gl.fp32.onnx
}
# Lane A (GPU): train, export and held-out losses of GL. Lane B (CPU): the two config arms.
( step train-gl train_gl; step export-gl export_gl; step heldout $T ml/torch/m6_heldout.py --device mps --out $H/heldout.json \
    --checkpoints h1-A=$M6/init/h1-A.pt G1=$M6/init/h4-g1.pt GM=$M6/train/m6-gm.pt GL=$H/train/m7-gl.pt \
    --teacher $C/L7 --expert $C/cache-1-pro $C/cache-1-turbo $H/cache/cache-1-pro-late $H/cache/cache-1-turbo-late ) &
LANE_A=$!
( while [ $(date +%s) -lt $DEADLINE ]; do sleep 60; kill -0 $$ 2>/dev/null || exit 0; done
  touch $H/DEADLINE; log "deadline 10:00 reached: stopping games"; pkill -f "$H/bin/blokee-pentobi"; sleep 2; pkill -x pentobi-gtp ) &
for a in P-L9-NONET P-L9-RIB; do
  step smoke-$a play smoke pro $a 1 108580000 7 4
  [ -f $H/DEADLINE ] && exit 0
  step screen-$a play screen pro $a 300 108581000 7 10
done
wait $LANE_A
ARMS="P-L9-NONET P-L9-RIB"
if [ -f $S/export-gl.done ] && [ ! -f $H/DEADLINE ]; then
  step smoke-GL play smoke pro GL 1 108580000 7 4
  step screen-GL play screen pro GL 300 108581000 7 10 && ARMS="$ARMS GL"
else
  log "GL not screened (training/export failed or deadline)"
fi
[ -f $S/screen-GL.done ] && ARMS="P-L9-NONET P-L9-RIB GL"
step read-screen $P engine-rs/scripts/hq_tools.py screen $H pro $ARMS
SEL=$($P -c "import json;print(json.load(open('$H/pro-screen.json'))['selected'] or '')")
[ -n "$SEL" ] || { log "no arm cleared; no confirmation (null)"; log "mac M7 DONE"; exit 0; }
log "selected for confirmation: $SEL"
for cfg in control $SEL; do
  [ -f $H/DEADLINE ] && { log "deadline: confirmation paused (resumable)"; exit 0; }
  step confirm-$cfg play confirm pro $cfg 800 108600000 7 10
done
step read-confirm $P engine-rs/scripts/hq_tools.py confirm $H pro
log "mac M7 DONE"
