#!/usr/bin/env bash
# Mac screen M4 (research_paper/v5_hybrid_preregistered.md, "Mac screen M4"): P-RIB, P-T512 and P-OPEN against one
# shared v5.5e-pro control at Pentobi L7, network on the Mac's CPU. Resumable (tmp/mac-m4/steps).
# usage (repo root): ORT_DYLIB_PATH=<libonnxruntime.dylib> nohup bash engine-rs/scripts/mac-m4-chain.sh >> tmp/mac-m4/night.log 2>&1 &
set -u
cd "$(git rev-parse --show-toplevel)"
H=tmp/mac-m4
[ -n "${ORT_DYLIB_PATH:-}" ] || { echo "set ORT_DYLIB_PATH"; exit 1; }
MAC_ORT=$ORT_DYLIB_PATH
source engine-rs/scripts/hq_lib.sh 2>/dev/null  # also sources the PC's Linux h0-env.sh, which resets ORT_DYLIB_PATH
export ORT_DYLIB_PATH=$MAC_ORT
P=tmp/mac/ort-venv/bin/python
SMI=true
DEADLINE=$(date -j -f "%Y-%m-%d %H:%M" "2026-12-02 07:00" +%s)
log "chain start ($(git rev-parse --short HEAD)) on the Mac"
pin_mac() {
  cp engine-rs/target-ort/release/blokee-pentobi engine-rs/target-ort/release/blokee-match \
     engine-rs/target-ort/release/examples/h2_cost $H/bin/ && git rev-parse HEAD > $H/bin/COMMIT
}
step build pin_mac
python3 - <<'PY'
import json
d = "tmp/mac-m4"
c = json.load(open("engine-rs/configs/v5.5e-pro.json"))
e = c["native"]["net"]["evaluator"]; e["device"] = "cpu"; e["threads"] = 1
json.dump(c, open(f"{d}/configs/control.json", "w"), indent=1)
def arm(extra):
    a = json.loads(json.dumps(c)); a["native"]["net"].update(extra); return a
json.dump(arm({"rootBlend": 1.0, "interiorBlend": 1.0}), open(f"{d}/dev/P-RIB-template.json", "w"), indent=1)
json.dump(arm({"interiorVisits": 512}), open(f"{d}/dev/P-T512-template.json", "w"), indent=1)
json.dump(arm({"networkOpeningMaxOwnMove": 3}), open(f"{d}/configs/P-OPEN.json", "w"), indent=1)
PY
ARMS=P-OPEN
for a in P-RIB P-T512; do
  step cal-$a $P engine-rs/scripts/hq_tools.py calibrate $H $a $H/configs/control.json $H/dev/$a-template.json 150
  ARMS="$a $ARMS"
done
for a in $ARMS; do step smoke-$a play smoke pro $a 1 108500000 7 4; done
for cfg in control $ARMS; do step screen-$cfg play screen pro $cfg 300 108510000 7 10; done
step read-screen $P engine-rs/scripts/hq_tools.py screen $H pro $ARMS
SEL=$($P -c "import json;print(json.load(open('$H/pro-screen.json'))['selected'] or '')")
[ -n "$SEL" ] || { log "no arm cleared; no confirmation (null)"; log "mac M4 DONE"; exit 0; }
log "selected for confirmation: $SEL"
# Confirmation, stopped at the deadline (prereg): a watcher ends the bridge and its Pentobi processes; resumable.
( while [ $(date +%s) -lt $DEADLINE ]; do sleep 60; kill -0 $$ 2>/dev/null || exit 0; done
  touch $H/DEADLINE; pkill -x blokee-pentobi; sleep 2; pkill -x pentobi-gtp ) &
for cfg in control $SEL; do
  [ -f $H/DEADLINE ] && { log "deadline 07:00 reached; confirmation paused (resumable)"; exit 0; }
  step confirm-$cfg play confirm pro $cfg 800 108520000 7 10
done
step read-confirm $P engine-rs/scripts/hq_tools.py confirm $H pro
log "mac M4 DONE"
