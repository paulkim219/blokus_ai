#!/usr/bin/env bash
# Mac night runs M1 and M2 (research_paper/v5_hybrid_preregistered.md, "Mac night runs M1 and M2"), on the Mac with the
# network on the CPU provider. M1: P-IB100 (v5.5e-pro, interiorBlend 1.0) vs v5.5e-pro, 300-seed screen at Pentobi L7.
# M2: v5.5e-turbo benchmark at L6/L7 on stage 2's fixed seeds. Resumable (tmp/mac/steps). Stop: kill the chain; rerun.
# usage (repo root): ORT_DYLIB_PATH=<libonnxruntime.dylib> nohup bash engine-rs/scripts/mac-night-chain.sh >> tmp/mac/night.log 2>&1 &
set -u
cd "$(git rev-parse --show-toplevel)"
H=tmp/mac
[ -n "${ORT_DYLIB_PATH:-}" ] || { echo "set ORT_DYLIB_PATH"; exit 1; }
MAC_ORT=$ORT_DYLIB_PATH
source engine-rs/scripts/hq_lib.sh 2>/dev/null  # also sources the PC's Linux h0-env.sh, which resets ORT_DYLIB_PATH
export ORT_DYLIB_PATH=$MAC_ORT
P=$H/ort-venv/bin/python
SMI=true
log "chain start ($(git rev-parse --short HEAD)) on the Mac"
pin_mac() {
  cp engine-rs/target-ort/release/blokee-pentobi engine-rs/target-ort/release/blokee-match \
     engine-rs/target-ort/release/examples/h2_cost $H/bin/ && git rev-parse HEAD > $H/bin/COMMIT
}
step build pin_mac
cpu_cfg() { # <in.json> <out.json> [interiorBlend]
  python3 - "$@" <<'PY'
import json, sys
c = json.load(open(sys.argv[1]))
e = c["native"]["net"]["evaluator"]; e["device"] = "cpu"; e["threads"] = 1
if len(sys.argv) > 3:
    c["native"]["net"]["interiorBlend"] = float(sys.argv[3])
json.dump(c, open(sys.argv[2], "w"), indent=1)
PY
}
cpu_cfg engine-rs/configs/v5.5e-pro.json $H/configs/control.json
cpu_cfg engine-rs/configs/v5.5e-pro.json $H/dev/P-IB100-template.json 1.0
cpu_cfg engine-rs/configs/v5.5e-turbo.json $H/configs/v5.5e-turbo-cpu.json

# M1
step cal-P-IB100 $P engine-rs/scripts/hq_tools.py calibrate $H P-IB100 $H/configs/control.json $H/dev/P-IB100-template.json 150
step smoke play smoke pro P-IB100 1 108000000 7 4
for cfg in control P-IB100; do step screen-$cfg play screen pro $cfg 300 108010000 7 10; done
step read-screen $P engine-rs/scripts/hq_tools.py screen $H pro P-IB100

# M2
step bench-v5.5e-turbo-L6 bench_play v5.5e-turbo $H/configs/v5.5e-turbo-cpu.json 6 200 106920000 12
step bench-v5.5e-turbo-L7 bench_play v5.5e-turbo $H/configs/v5.5e-turbo-cpu.json 7 100 106930000 10
step bench-v5.5e-turbo $P engine-rs/scripts/hq_tools.py bench $H v5.5e-turbo 6 7
log "mac night DONE"
