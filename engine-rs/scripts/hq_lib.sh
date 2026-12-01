# Shared shell functions for the hybrid queue's stage chains (sourced; set H to the stage directory first).
#   step <name> <command...>   skipped if $H/steps/<name>.done; output in $H/steps/<name>.log; failure stops the chain
#   play <phase> <tier> <config-name> <seeds> <seed-base> <level> <threads>
#                              blokee-pentobi one-blokee, per-seat Pentobi processes, book on, budget 300, 4 rotations;
#                              config $H/configs/<config-name>.json; logs $H/games/<phase>-<tier>-<config-name>.*
#   build_pin                  cargo build --features ort (bins + examples), pinned into $H/bin
S=$H/steps; G=$H/games
mkdir -p $S $G $H/configs $H/dev $H/bin
P=ml/.venv-hybrid/bin/python
PENTOBI=$HOME/src/pentobi-build/pentobi_gtp/pentobi-gtp; BOOK=$HOME/src/pentobi/opening_books/book_classic.blksgf
SMI=/usr/lib/wsl/lib/nvidia-smi
log() { echo "$(date '+%F %T') $*" | tee -a $H/chain.log; }
fail() { log "FAILED at step $1 (see $S/$1.log)"; echo "$(basename $H) chain FAILED at step $1 at $(date '+%F %T'); log $S/$1.log" > $H/SUMMARY.txt; exit 1; }
step() {
  local name=$1; shift
  [ -f $S/$name.done ] && return 0
  log "step $name: start"
  local t0=$(date +%s)
  if "$@" >> $S/$name.log 2>&1; then touch $S/$name.done; log "step $name: done in $(( ($(date +%s) - t0) / 60 )) min"
  else fail $name; fi
}
# Games at once, scaled by tmp/queue/thread-scale ("<num> <den>", e.g. "10 7" after WSL memory went 15 -> 24 GB;
# Paul, 2026-11-30). Results do not depend on it: Blokee plays fixed iterations and Pentobi fixed levels. Absent: unchanged.
scaled_threads() {
  local t=$1 f=tmp/queue/thread-scale
  [ -f $f ] || { echo $t; return; }
  read num den < $f; t=$(( (t * num + den - 1) / den )); [ $t -gt 14 ] && t=14; echo $t
}
play() {
  local phase=$1 tier=$2 cfg=$3 seeds=$4 base=$5 level=$6 threads=$(scaled_threads $7)
  local out=$G/$phase-$tier-$cfg
  $SMI --query-gpu=power.draw,utilization.gpu --format=csv,noheader -l 5 >> $out.gpu.csv 2>/dev/null &
  local smi=$!
  $H/bin/blokee-pentobi --blokee $H/configs/$cfg.json --blokee-name $cfg --pentobi $PENTOBI --book $BOOK --mode one-blokee \
    --gtp-processes per-seat --level $level --budget 300 --threads $threads --seeds $seeds --seed-base $base \
    --label $(basename $H)-$phase-$tier-$cfg --out $out.jsonl --moves-out $out.moves.jsonl
  local rc=$?
  kill $smi 2>/dev/null
  [ $rc -eq 0 ] && [ "$(wc -l < $out.jsonl)" -eq $((seeds * 4)) ]
}
bench_play() { # <label> <config.json> <level> <seeds> <seed-base> <threads>  -> $G/bench-<label>-L<level>.*
  local label=$1 conf=$2 level=$3 seeds=$4 base=$5 threads=$(scaled_threads $6)
  local out=$G/bench-$label-L$level
  $H/bin/blokee-pentobi --blokee $conf --blokee-name $label --pentobi $PENTOBI --book $BOOK --mode one-blokee \
    --gtp-processes per-seat --level $level --budget 300 --threads $threads --seeds $seeds --seed-base $base \
    --label bench-$label-L$level --out $out.jsonl --moves-out $out.moves.jsonl
  local rc=$?
  [ $rc -eq 0 ] && [ "$(wc -l < $out.jsonl)" -eq $((seeds * 4)) ]
}
# The fixed pro benchmark (queue prereg, "pro benchmark"): L7 seeds 106,900,000-099 and L8 106,910,000-099, 4 games at
# once at L8 (memory: an eager pro tree and three level-8 processes), 7 at L7.
bench_pro() { # <label> <config.json>
  step bench-$1-L7 bench_play $1 $2 7 100 106900000 7
  step bench-$1-L8 bench_play $1 $2 8 100 106910000 4
  step bench-$1 $P engine-rs/scripts/hq_tools.py bench $H $1 7 8
}
best_pro() { python3 -c "import json;print(json.load(open('tmp/queue/best-pro.json'))['$1'])"; }
set_best_pro() { # <name> <config.json> <evidence>
  python3 -c "import json,sys;json.dump({'name':sys.argv[1],'config':sys.argv[2],'evidence':sys.argv[3]},open('tmp/queue/best-pro.json','w'),indent=1)" "$1" "$2" "$3"
}
[ -f tmp/queue/best-pro.json ] || { mkdir -p tmp/queue; set_best_pro v5.5e-pro engine-rs/configs/v5.5e-pro.json "H2 confirmation +2.09 vs v5.3-pro"; }
pin_h2b_bins() { # stages without new engine code reuse H2b's pinned binaries (no build between matches)
  cp tmp/h2b/bin/blokee-pentobi tmp/h2b/bin/blokee-match tmp/h2b/bin/h2_cost $H/bin/ && cp tmp/h2b/bin/COMMIT $H/bin/COMMIT
}
build_pin() {
  (cd engine-rs && CARGO_TARGET_DIR=target-ort cargo build --release --features ort --bins --examples) &&
  cp engine-rs/target-ort/release/blokee-pentobi engine-rs/target-ort/release/blokee-match engine-rs/target-ort/release/blokee-selfplay \
     engine-rs/target-ort/release/examples/h2_cost $H/bin/ &&
  git rev-parse --short HEAD > $H/bin/COMMIT
}
commit_results() { # <runs-dir-name> <message>
  mkdir -p research_paper/$1
  cp $H/SUMMARY.txt $H/chain.log research_paper/$1/ 2>/dev/null
  cp $H/*.json $H/dev/calibration-*.json research_paper/$1/ 2>/dev/null
  git add research_paper/v5_hybrid_results.md research_paper/$1 &&
  git commit -q -m "$2

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
}
source $HOME/.cargo/env
source engine-rs/scripts/h0-env.sh
