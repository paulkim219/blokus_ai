#!/usr/bin/env bash
# Queue stage "h3a" (research_paper/v5_hybrid_preregistered.md, "Queue stage 3: H3a"): the network's value at interior
# nodes (native.net.interiorValueVisits), pro first (against the best pro), then turbo (against v5.5e-turbo).
# Builds and tests the new engine code first (between matches). Resumable (tmp/h3a/steps).
set -u
cd "$(git rev-parse --show-toplevel)"
H=tmp/h3a
source engine-rs/scripts/hq_lib.sh
[ -f $S/report.done ] || echo "h3a running since $(date '+%F %T'); steps in $H/chain.log" > $H/SUMMARY.txt
log "chain start ($(git rev-parse --short HEAD))"
step build build_pin
tests() {
  (cd engine-rs && cargo test --release) || return 1
  (cd engine-rs && CARGO_TARGET_DIR=target-ort cargo test --release --features ort) || return 1
}
step tests tests

[ -f $H/configs/control-pro.json ] || cp "$(best_pro config)" $H/configs/control-pro.json
cp engine-rs/configs/v5.5e-turbo.json $H/configs/control-turbo.json
python3 - <<'PY'
import json
d = "tmp/h3a"
pro = json.load(open(f"{d}/configs/control-pro.json"))
turbo = json.load(open(f"{d}/configs/control-turbo.json"))
def arm(base, extra):
    c = json.loads(json.dumps(base)); c["native"]["net"].update(extra); return c
json.dump(arm(pro, {"interiorValueVisits": 8, "interiorValueChildren": 0}), open(f"{d}/dev/identity-pro.json", "w"), indent=1)
for nv in (8, 32):
    json.dump(arm(pro, {"interiorValueVisits": nv, "interiorValueChildren": 8}), open(f"{d}/dev/PV{nv}-template.json", "w"), indent=1)
    json.dump(arm(turbo, {"interiorVisits": 512, "interiorBlend": 0.0, "interiorValueVisits": nv, "interiorValueChildren": 8}),
              open(f"{d}/dev/TV{nv}-template.json", "w"), indent=1)
PY
# Identity: the value plumbing with zero children evaluated must play the control's games exactly.
identity() {
  for which in identity control; do
    local cfg=$H/dev/identity-pro.json; [ $which = control ] && cfg=$H/configs/control-pro.json
    rm -f $H/dev/id-$which.jsonl
    $H/bin/blokee-match --challenger $cfg --champion engine-rs/configs/v5.3-turbo.json --seeds 2 --seed-base 106800200 --budget 300 \
      --threads 4 --label h3a-id --out $H/dev/id-$which.jsonl > /dev/null 2>&1 || return 1
    python3 -c "import json,sys
for l in open(sys.argv[1]):
    d=json.loads(l); [d.pop(k,None) for k in ('challengerSeconds','challenger')]; print(json.dumps(d,sort_keys=True))" $H/dev/id-$which.jsonl | sort > $H/dev/id-$which.cmp
  done
  cmp -s $H/dev/id-identity.cmp $H/dev/id-control.cmp && echo "IDENTITY: interiorValueVisits 8 with 0 children plays the control's $(wc -l < $H/dev/id-control.cmp) games"
}
step identity identity

# Pro (first).
for nv in 8 32; do step cal-PV$nv $P engine-rs/scripts/hq_tools.py calibrate $H PV$nv $H/configs/control-pro.json $H/dev/PV$nv-template.json 150; done
for nv in 8 32; do step smoke-PV$nv play smoke pro PV$nv 1 106800000 7 4; done
cp $H/configs/control-pro.json $H/configs/control.json
for cfg in control PV8 PV32; do step screen-pro-$cfg play screen pro $cfg 300 106820000 7 7; done
step read-screen-pro $P engine-rs/scripts/hq_tools.py screen $H pro PV8 PV32
SEL=$($P -c "import json;print(json.load(open('$H/pro-screen.json'))['selected'] or '')")
if [ -n "$SEL" ]; then
  for cfg in control $SEL; do step confirm-pro-$cfg play confirm pro $cfg 800 106840000 7 7; done
  step read-confirm-pro $P engine-rs/scripts/hq_tools.py confirm $H pro
  if $P -c "import json,sys;sys.exit(0 if json.load(open('$H/pro-confirm.json'))['pass'] else 1)"; then
    set_best_pro h3a-$SEL $H/configs/$SEL.json "h3a confirmation vs the previous best pro"
    log "new best pro: $SEL (candidate; Paul names)"
    bench_pro h3a-$SEL $H/configs/$SEL.json
  fi
else log "pro: no arm cleared; no confirmation (null)"; fi

# Turbo (second; cheap).
for nv in 8 32; do step cal-TV$nv $P engine-rs/scripts/hq_tools.py calibrate $H TV$nv $H/configs/control-turbo.json $H/dev/TV$nv-template.json 150; done
for nv in 8 32; do step smoke-TV$nv play smoke turbo TV$nv 1 106800100 6 4; done
cp $H/configs/control-turbo.json $H/configs/control.json
for cfg in control TV8 TV32; do step screen-turbo-$cfg play screen turbo $cfg 300 106810000 6 12; done
step read-screen-turbo $P engine-rs/scripts/hq_tools.py screen $H turbo TV8 TV32
SEL=$($P -c "import json;print(json.load(open('$H/turbo-screen.json'))['selected'] or '')")
if [ -n "$SEL" ]; then
  for cfg in control $SEL; do step confirm-turbo-$cfg play confirm turbo $cfg 800 106830000 6 12; done
  step read-confirm-turbo $P engine-rs/scripts/hq_tools.py confirm $H turbo
else log "turbo: no arm cleared; no confirmation (null)"; fi

report() {
  { echo "**Identity:** $(grep IDENTITY $S/identity.log)"; } > $H/extra.md
  $P engine-rs/scripts/hq_tools.py report $H "Queue stage 3: H3a, the network value at interior nodes" H3A pro:7:best-pro turbo:6:v5.5e-turbo &&
  commit_results hybrid_h3a_runs "Hybrid queue stage 3 (H3a) results, generated on the PC"
}
step report report
log "h3a DONE"
