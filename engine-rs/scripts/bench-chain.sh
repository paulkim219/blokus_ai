#!/usr/bin/env bash
# Queue stage "bench" (research_paper/v5_hybrid_preregistered.md, "Queue stage 2: pro benchmark"): docs/BENCHMARK.md's
# break-even level for the best pro (L7/L8, fixed seeds) and for v5.5e-pro if different, and for v5.5e-turbo (L6/L7), on
# the PC. Resumable (tmp/bench-h/steps).
set -u
cd "$(git rev-parse --show-toplevel)"
H=tmp/bench-h
source engine-rs/scripts/hq_lib.sh
[ -f $S/report.done ] || echo "bench running since $(date '+%F %T'); steps in $H/chain.log" > $H/SUMMARY.txt
log "chain start ($(git rev-parse --short HEAD))"
step build pin_h2b_bins
BEST=$(best_pro name); BESTCFG=$(best_pro config)
bench_pro $BEST $BESTCFG
[ "$BEST" != v5.5e-pro ] && bench_pro v5.5e-pro engine-rs/configs/v5.5e-pro.json
step bench-v5.5e-turbo-L6 bench_play v5.5e-turbo engine-rs/configs/v5.5e-turbo.json 6 200 106920000 12
step bench-v5.5e-turbo-L7 bench_play v5.5e-turbo engine-rs/configs/v5.5e-turbo.json 7 100 106930000 10
step bench-v5.5e-turbo $P engine-rs/scripts/hq_tools.py bench $H v5.5e-turbo 6 7
report() {
  $P engine-rs/scripts/hq_tools.py report $H "Queue stage 2: pro and turbo benchmark on the PC" BENCHH &&
  commit_results hybrid_bench_runs "Hybrid queue stage 2 (benchmark on the PC) results, generated on the PC"
}
step report report
log "bench DONE"
