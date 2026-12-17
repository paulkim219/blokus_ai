#!/usr/bin/env bash
# Mac M6 (research_paper/v5_hybrid_preregistered.md, "Mac M6"; canvas item 4): H4's generation-1 recipe retrained with
# the expert targets split equally between the turbo and pro self-play (GM), on the Mac's GPU (MPS); then GM and H4's G1
# inside v5.5e-pro against v5.5e-pro at Pentobi L7, network on the Mac's CPU. While GM trains, the control's and G1's
# screen games are played on the CPU (results do not depend on load: fixed iterations, fixed levels). The ONNX export
# runs on the PC (same exporter as H4; the Mac's torch has no onnx). Resumable (tmp/mac-m6/steps).
# usage (repo root): ORT_DYLIB_PATH=<libonnxruntime.dylib> nohup caffeinate -i bash engine-rs/scripts/mac-m6-chain.sh >> tmp/mac-m6/night.log 2>&1 &
set -u
cd "$(git rev-parse --show-toplevel)"
H=tmp/mac-m6
[ -n "${ORT_DYLIB_PATH:-}" ] || { echo "set ORT_DYLIB_PATH"; exit 1; }
MAC_ORT=$ORT_DYLIB_PATH
source engine-rs/scripts/hq_lib.sh 2>/dev/null  # also sources the PC's Linux h0-env.sh, which resets ORT_DYLIB_PATH
export ORT_DYLIB_PATH=$MAC_ORT
P=tmp/mac/ort-venv/bin/python
T=/Users/paulkim/Blokee/ml/.venv-torch/bin/python   # torch 2.14.1 with MPS (read-only use of that venv)
SMI=true
C=$H/cache
mkdir -p $H/configs $H/dev $H/games $H/steps $H/bin $H/train $H/onnx
log "chain start ($(git rev-parse --short HEAD)) on the Mac"
pin_mac() {
  cp engine-rs/target-ort/release/blokee-pentobi engine-rs/target-ort/release/blokee-match \
     engine-rs/target-ort/release/examples/h2_cost $H/bin/ && git rev-parse HEAD > $H/bin/COMMIT
}
step build pin_mac
check_inputs() {
  shasum -a 256 -c - <<'SHA'
9832b94cbd956605688c05fc662a132006df7db3b30c41b0a6ef5d8c805d490e  tmp/mac-m5/models/h4-g1.fp32.onnx
SHA
  for d in turbo pro L7 L8 cache-1-turbo cache-1-pro; do [ -f $C/$d/meta.json ] || return 1; done
  [ "$(python3 -c "import json;print(sum(json.load(open('$C/cache-1-'+t+'/meta.json'))['records'] for t in ('turbo','pro')))")" = 519916 ]
}
step inputs check_inputs
python3 - <<'PY'
import json
d = "tmp/mac-m6"
c = json.load(open("engine-rs/configs/v5.5e-pro.json"))
e = c["native"]["net"]["evaluator"]; e["device"] = "cpu"; e["threads"] = 1
json.dump(c, open(f"{d}/configs/control.json", "w"), indent=1)
for arm, model in [("G1", "tmp/mac-m5/models/h4-g1.fp32.onnx"), ("GM", f"{d}/onnx/m6-gm.fp32.onnx")]:
    a = json.loads(json.dumps(c)); a["native"]["net"]["evaluator"]["model"] = model
    json.dump(a, open(f"{d}/configs/{arm}.json", "w"), indent=1)
PY

train_gm() {
  $T ml/torch/train_v3.py --selfplay $C/turbo $C/pro --teacher $C/L7 $C/L8 --expert $C/cache-1-turbo $C/cache-1-pro \
    --expert-equal --init $H/init/h1-A.pt --steps 15000 --name m6-gm --out $H/train --device mps
}
export_gm() { # on the PC, with H4's exporter and venv; the network comes back with its manifest
  ssh blokee-pc 'mkdir -p ~/Blokee-hybrid/tmp/m6/train ~/Blokee-hybrid/tmp/m6/onnx' &&
  scp -q $H/train/m6-gm.pt blokee-pc:Blokee-hybrid/tmp/m6/train/ &&
  ssh blokee-pc 'cd ~/Blokee-hybrid && ml/.venv-hybrid/bin/python ml/torch/onnx_export_v3.py --checkpoint tmp/m6/train/m6-gm.pt --out tmp/m6/onnx/m6-gm' &&
  scp -q blokee-pc:Blokee-hybrid/tmp/m6/onnx/m6-gm.fp32.onnx blokee-pc:Blokee-hybrid/tmp/m6/onnx/m6-gm.manifest.json $H/onnx/ &&
  python3 -c "
import hashlib, json, sys
m = json.load(open('$H/onnx/m6-gm.manifest.json'))['files']['m6-gm.fp32.onnx']
assert hashlib.sha256(open('$H/onnx/m6-gm.fp32.onnx','rb').read()).hexdigest() == m['sha256']; print('sha256 ok', m['sha256'])"
}
# Lane A (GPU): train and export GM. Lane B (CPU): the control's and G1's screen games.
( step train-gm train_gm; step export-gm export_gm; step heldout $T ml/torch/m6_heldout.py --device mps --out $H/heldout.json \
    --checkpoints h1-A=$H/init/h1-A.pt G1=$H/init/h4-g1.pt GM=$H/train/m6-gm.pt \
    --teacher $C/L7 --expert $C/cache-1-pro $C/cache-1-turbo ) &
LANE_A=$!
step smoke-G1 play smoke pro G1 1 108580000 7 4
for cfg in control G1; do step screen-$cfg play screen pro $cfg 300 108581000 7 10; done
wait $LANE_A
[ -f $S/export-gm.done ] || { log "GM training or export did not finish; see $S"; exit 1; }
step smoke-GM play smoke pro GM 1 108580000 7 4
step screen-GM play screen pro GM 300 108581000 7 10
step read-screen $P engine-rs/scripts/hq_tools.py screen $H pro G1 GM
SEL=$($P -c "import json;print(json.load(open('$H/pro-screen.json'))['selected'] or '')")
[ -n "$SEL" ] || { log "no arm cleared; no confirmation (null)"; log "mac M6 DONE"; exit 0; }
log "selected for confirmation: $SEL"
for cfg in control $SEL; do step confirm-$cfg play confirm pro $cfg 800 108582000 7 10; done
step read-confirm $P engine-rs/scripts/hq_tools.py confirm $H pro
log "mac M6 DONE"
