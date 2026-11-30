#!/usr/bin/env bash
# Queue stage "h2c" (research_paper/v5_hybrid_preregistered.md, "H2c"): the root-prior arm R100 at nano (vs v5.3-nano,
# Pentobi L1) and lite (vs v5.3-lite, L3), calibrated with a secant/bisection rule. Approved by Paul on 2026-11-30.
# Resumable (tmp/h2c/steps).
set -u
cd "$(git rev-parse --show-toplevel)"
H=tmp/h2c
source engine-rs/scripts/hq_lib.sh
[ -f $S/report.done ] || echo "h2c running since $(date '+%F %T'); steps in $H/chain.log" > $H/SUMMARY.txt
log "chain start ($(git rev-parse --short HEAD))"
step build pin_h2b_bins
#        tier level smoke     screen    confirm
for spec in "nano 1 107600000 107610000 107630000" "lite 3 107600100 107620000 107640000"; do
  set -- $spec; tier=$1; level=$2; smoke=$3; screen=$4; confirm=$5
  step dev-$tier python3 engine-rs/scripts/h2c_calibrate.py $tier
  ARM=$(python3 -c "import json;print(' '.join(json.load(open('$H/arms-$tier.json'))['runnable']))")
  if [ -z "$ARM" ]; then log "$tier: the R100 arm cannot run at equal wall time (see $H/arms-$tier.json); no games"; continue; fi
  cp engine-rs/configs/v5.3-$tier.json $H/configs/control.json
  step smoke-$tier play smoke $tier $ARM 1 $smoke $level 4
  for cfg in control $ARM; do step screen-$tier-$cfg play screen $tier $cfg 300 $screen $level 12; done
  step read-screen-$tier $P engine-rs/scripts/hq_tools.py screen $H $tier $ARM
  SEL=$($P -c "import json;print(json.load(open('$H/$tier-screen.json'))['selected'] or '')")
  if [ -n "$SEL" ]; then
    for cfg in control $SEL; do step confirm-$tier-$cfg play confirm $tier $cfg 800 $confirm $level 12; done
    step read-confirm-$tier $P engine-rs/scripts/hq_tools.py confirm $H $tier
  else log "$tier: the arm did not clear; no confirmation (null)"; fi
done
report() {
  $P - > $H/extra.md <<'PY'
import json
print("**Arms and backends** (development steps):\n")
for t in ("nano", "lite"):
    try:
        a = json.load(open(f"tmp/h2c/arms-{t}.json")); b = json.load(open(f"tmp/h2c/dev/backend-{t[0].upper()}-R100.json"))
        for n, s in a["arms"].items():
            print(f"- {t} {n}: backend {s['device']} (CUDA {b['cudaMs']:.2f} ms, CPU {b['cpuMs']:.2f} ms, control {b['controlMs']:.2f} ms); "
                  + (f"runs at iterationScale {s['iterationScale']:.4f} (ratio {s['ratio']:.3f})" if s["run"] else f"not run: {s['reason']}"))
    except OSError:
        pass
PY
  $P engine-rs/scripts/hq_tools.py report $H "H2c: the root-prior arm at nano and lite (secant calibration)" H2C nano:1:v5.3-nano lite:3:v5.3-lite &&
  commit_results hybrid_h2c_runs "Hybrid H2c results (R100 at nano and lite), generated on the PC"
}
step report report
log "h2c DONE"
