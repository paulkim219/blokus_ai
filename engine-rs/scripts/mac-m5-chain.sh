#!/usr/bin/env bash
# Mac screen M5 (research_paper/v5_hybrid_preregistered.md, "Mac screen M5"): H4's networks G1-G3 inside v5.5e-turbo
# (vs v5.5e-turbo at Pentobi L6) and inside v5.5e (vs v5.5e at L5), network on the Mac's CPU. Only the model file
# changes, so each tier keeps its control's iterationScale (same architecture, same network cost). Resumable
# (tmp/mac-m5/steps). Needs tmp/mac-m5/models/h4-g{1,2,3}.fp32.onnx (copied from the PC's tmp/h4/onnx).
# usage (repo root): ORT_DYLIB_PATH=<libonnxruntime.dylib> nohup bash engine-rs/scripts/mac-m5-chain.sh >> tmp/mac-m5/night.log 2>&1 &
set -u
cd "$(git rev-parse --show-toplevel)"
H=tmp/mac-m5
[ -n "${ORT_DYLIB_PATH:-}" ] || { echo "set ORT_DYLIB_PATH"; exit 1; }
MAC_ORT=$ORT_DYLIB_PATH
source engine-rs/scripts/hq_lib.sh 2>/dev/null  # also sources the PC's Linux h0-env.sh, which resets ORT_DYLIB_PATH
export ORT_DYLIB_PATH=$MAC_ORT
P=tmp/mac/ort-venv/bin/python
SMI=true
log "chain start ($(git rev-parse --short HEAD)) on the Mac"
pin_mac() {
  cp engine-rs/target-ort/release/blokee-pentobi engine-rs/target-ort/release/blokee-match \
     engine-rs/target-ort/release/examples/h2_cost $H/bin/ && git rev-parse HEAD > $H/bin/COMMIT
}
step build pin_mac
check_models() {
  shasum -a 256 -c - <<'SHA'
9832b94cbd956605688c05fc662a132006df7db3b30c41b0a6ef5d8c805d490e  tmp/mac-m5/models/h4-g1.fp32.onnx
ceefd7e3e9c656130a343d3414fac14d419fe244dba02e884a41bd84237477fc  tmp/mac-m5/models/h4-g2.fp32.onnx
c16ad5b57ecc120d142eaeeea784d18645ded7cdf638804857c9402ccc6e0379  tmp/mac-m5/models/h4-g3.fp32.onnx
SHA
}
step models check_models
python3 - <<'PY'
import json
d = "tmp/mac-m5"
for tier, src in [("turbo", "v5.5e-turbo"), ("base", "v5.5e")]:
    c = json.load(open(f"engine-rs/configs/{src}.json"))
    e = c["native"]["net"]["evaluator"]; e["device"] = "cpu"; e["threads"] = 1
    json.dump(c, open(f"{d}/configs/control-{tier}.json", "w"), indent=1)
    for g in (1, 2, 3):
        a = json.loads(json.dumps(c)); a["native"]["net"]["evaluator"]["model"] = f"{d}/models/h4-g{g}.fp32.onnx"
        json.dump(a, open(f"{d}/configs/G{g}-{tier}.json", "w"), indent=1)
PY
# play() reads $H/configs/<cfg>.json; each tier's configs are copied to the names the screen reader expects.
use_tier() { for c in control G1 G2 G3; do cp $H/configs/$c-$1.json $H/configs/$c.json; done; }
run_tier() { # <tier> <level> <screen seed-base> <confirm seed-base>
  local tier=$1 level=$2 sb=$3 cb=$4
  use_tier $tier
  for a in G1 G2 G3; do step smoke-$tier-$a play smoke $tier $a 1 108530000 $level 4; done
  for cfg in control G1 G2 G3; do step screen-$tier-$cfg play screen $tier $cfg 300 $sb $level 12; done
  step read-screen-$tier $P engine-rs/scripts/hq_tools.py screen $H $tier G1 G2 G3
}
run_tier turbo 6 108540000 108560000
run_tier base 5 108550000 108570000
for spec in turbo:6:108560000 base:5:108570000; do
  IFS=: read tier level cb <<< "$spec"
  SEL=$($P -c "import json;print(json.load(open('$H/$tier-screen.json'))['selected'] or '')")
  if [ -z "$SEL" ]; then log "$tier: no arm cleared; no confirmation (null)"; continue; fi
  log "$tier: selected for confirmation: $SEL"
  use_tier $tier
  for cfg in control $SEL; do step confirm-$tier-$cfg play confirm $tier $cfg 800 $cb $level 12; done
  step read-confirm-$tier $P engine-rs/scripts/hq_tools.py confirm $H $tier
done
log "mac M5 DONE"
