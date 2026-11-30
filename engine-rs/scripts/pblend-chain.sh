#!/usr/bin/env bash
# Queue stage "pblend" (research_paper/v5_hybrid_preregistered.md, "Queue stage 1: pro blend arm"): P-R100I = v5.5e-pro
# with root blend 1.0, against v5.5e-pro at equal wall time, Pentobi level 7. Resumable (tmp/pblend/steps).
set -u
cd "$(git rev-parse --show-toplevel)"
H=tmp/pblend
source engine-rs/scripts/hq_lib.sh
[ -f $S/report.done ] || echo "pblend running since $(date '+%F %T'); steps in $H/chain.log" > $H/SUMMARY.txt
log "chain start ($(git rev-parse --short HEAD))"
step build pin_h2b_bins
cp engine-rs/configs/v5.5e-pro.json $H/configs/control.json
python3 - <<'PY'
import json
c = json.load(open("engine-rs/configs/v5.5e-pro.json"))
c["native"]["net"]["rootBlend"] = 1.0
json.dump(c, open("tmp/pblend/dev/P-R100I-template.json", "w"), indent=1)
PY
step cal-P-R100I $P engine-rs/scripts/hq_tools.py calibrate $H P-R100I $H/configs/control.json $H/dev/P-R100I-template.json 150
step smoke play smoke pro P-R100I 1 106700000 7 4
for cfg in control P-R100I; do step screen-$cfg play screen pro $cfg 300 106710000 7 7; done
step read-screen $P engine-rs/scripts/hq_tools.py screen $H pro P-R100I
SEL=$($P -c "import json;print(json.load(open('$H/pro-screen.json'))['selected'] or '')")
if [ -n "$SEL" ]; then
  for cfg in control $SEL; do step confirm-$cfg play confirm pro $cfg 800 106720000 7 7; done
  step read-confirm $P engine-rs/scripts/hq_tools.py confirm $H pro
  if $P -c "import json,sys;sys.exit(0 if json.load(open('$H/pro-confirm.json'))['pass'] else 1)"; then
    set_best_pro P-R100I $H/configs/P-R100I.json "pblend confirmation vs v5.5e-pro"; log "new best pro: P-R100I (candidate; Paul names)"
  fi
else log "no arm cleared; no confirmation (null)"; fi
report() {
  $P engine-rs/scripts/hq_tools.py report $H "Queue stage 1: pro blend arm P-R100I vs v5.5e-pro" PBLEND pro:7:v5.5e-pro &&
  commit_results hybrid_pblend_runs "Hybrid queue stage 1 (pro blend arm) results, generated on the PC"
}
step report report
log "pblend DONE"
