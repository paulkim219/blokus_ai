#!/usr/bin/env bash
# v5.6 M7c (research_paper/v56_m7c_gl_confirm_preregistered.md): independent confirmation of M7's GL network against
# v5.5e-pro on 800 fresh seeds 108,600,000-799 x 4 rotations, Pentobi L7, network on the Mac's CPU, the Mac alone.
# No deadline, no interim reads. Resumable (tmp/mac-m7c/steps).
# usage (repo root): ORT_DYLIB_PATH=<libonnxruntime.dylib> nohup caffeinate -i -s bash engine-rs/scripts/mac-m7c-chain.sh >> tmp/mac-m7c/night.log 2>&1 &
set -u
cd "$(git rev-parse --show-toplevel)"
H=tmp/mac-m7c
[ -n "${ORT_DYLIB_PATH:-}" ] || { echo "set ORT_DYLIB_PATH"; exit 1; }
MAC_ORT=$ORT_DYLIB_PATH
source engine-rs/scripts/hq_lib.sh 2>/dev/null  # also sources the PC's Linux h0-env.sh, which resets ORT_DYLIB_PATH
export ORT_DYLIB_PATH=$MAC_ORT
P=/Users/paulkim/Blokee-hybrid/tmp/mac/ort-venv/bin/python
SMI=true
GL_SHA=795965c17a9392f19746dec40add3c34aa3cf8270e467abe7b1a9ee2affe719b
NET_SHA=$(shasum -a 256 engine-rs/models/v5.5e-net.fp32.onnx | cut -d' ' -f1)
log "chain start ($(git rev-parse --short HEAD)) on the Mac; v5.5e-net sha256 $NET_SHA"
check_frozen() {
  echo "$GL_SHA  engine-rs/models/m7-gl.fp32.onnx" | shasum -a 256 -c -
  shasum -a 256 engine-rs/models/v5.5e-net.fp32.onnx $H/bin/blokee-pentobi $H/configs/*.json
}
step frozen-before check_frozen
# Identity: the frozen GL (committed copy) replays M7's GL screen games on seed 108,581,000 move for move (4/4).
identity() {
  play identity pro GL 1 108581000 7 4 && $P - <<'EOF'
import json
def moves(p): return {(d["seed"], d["seat"]): d["moves"] for d in map(json.loads, open(p)) if d["seed"] == 108581000}
a, b = moves("tmp/mac-m7/games/screen-pro-GL.moves.jsonl"), moves("tmp/mac-m7c/games/identity-pro-GL.moves.jsonl")
assert len(b) == 4 and all(a[k] == b[k] for k in b), "GL identity failed"
print("GL identity 4/4")
EOF
}
step identity-GL identity
echo '{"tier": "pro", "selected": "GL", "note": "designated by the M7c preregistration, not by a cleared screen"}' > $H/pro-screen.json
for cfg in control GL; do
  step confirm-$cfg play confirm pro $cfg 800 108600000 7 10
done
step frozen-after check_frozen
step read-confirm $P engine-rs/scripts/hq_tools.py confirm $H pro
log "mac M7c DONE"
