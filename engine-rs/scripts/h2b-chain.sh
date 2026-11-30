#!/usr/bin/env bash
# Hybrid H2b (research_paper/v5_hybrid_preregistered.md, "H2b", in force): the network at nano (Pentobi L1), lite (L3)
# and base (L5), H2's design; plus the identity check of the named v5.5e configs against the H2 configs they copy.
#
# Run on the PC from the repo root, in tmux:   bash engine-rs/scripts/h2b-chain.sh
# Resumable like h2-chain.sh: tmp/h2b/steps/<step>.done; match steps resume seed by seed. Writes tmp/h2b/SUMMARY.txt and
# the H2b results section, commits locally and pushes branch hybrid-h2b to `github` (Paul approved hybrid-* pushes).
set -u
cd "$(git rev-parse --show-toplevel)"
H=tmp/h2b; S=$H/steps; G=$H/games
mkdir -p $S $G $H/configs $H/dev $H/bin
P=ml/.venv-hybrid/bin/python
PENTOBI=$HOME/src/pentobi-build/pentobi_gtp/pentobi-gtp; BOOK=$HOME/src/pentobi/opening_books/book_classic.blksgf
SMI=/usr/lib/wsl/lib/nvidia-smi
log() { echo "$(date '+%F %T') $*" | tee -a $H/chain.log; }
fail() { log "FAILED at step $1 (see $S/$1.log); fix and rerun"; echo "H2b chain FAILED at step $1 at $(date '+%F %T'); log $S/$1.log" > $H/SUMMARY.txt; exit 1; }
step() {
  local name=$1; shift
  [ -f $S/$name.done ] && return 0
  log "step $name: start"
  local t0=$(date +%s)
  if "$@" >> $S/$name.log 2>&1; then touch $S/$name.done; log "step $name: done in $(( ($(date +%s) - t0) / 60 )) min"
  else fail $name; fi
}
source $HOME/.cargo/env
source engine-rs/scripts/h0-env.sh
[ -f $S/report.done ] || echo "H2b chain running since $(date '+%F %T'); steps in $H/chain.log" > $H/SUMMARY.txt
log "chain start ($(git rev-parse --short HEAD))"

build() {
  (cd engine-rs && CARGO_TARGET_DIR=target-ort cargo build --release --features ort --bins --examples) &&
  cp engine-rs/target-ort/release/blokee-pentobi engine-rs/target-ort/release/blokee-match engine-rs/target-ort/release/examples/h2_cost $H/bin/ &&
  git rev-parse --short HEAD > $H/bin/COMMIT
}
step build build

# 0. Naming identity (development seeds 106,000,000-001, not results): each named config plays the same games as
#    the H2 config it copies, same backend (CUDA), with blokee-match against the tier's v5.3 control.
naming() {
  local ok=0 pair name h2cfg ctl which cfg  # local: step() keeps its own step name in "name"
  for pair in "v5.5e-turbo:tmp/h2/configs/T-R100.json:engine-rs/configs/v5.3-turbo.json" \
              "v5.5e-pro:tmp/h2/configs/P-RI.json:tmp/h1/configs/v5.3-pro.json"; do
    IFS=: read name h2cfg ctl <<< "$pair"
    for which in named h2; do
      local cfg=engine-rs/configs/$name.json; [ $which = h2 ] && cfg=$h2cfg
      rm -f $H/dev/naming-$name-$which.jsonl
      $H/bin/blokee-match --challenger $cfg --champion $ctl --seeds 2 --seed-base 106000000 --budget 300 --threads 4 \
        --label naming --out $H/dev/naming-$name-$which.jsonl > /dev/null 2>&1 || return 1
      python3 -c "import json,sys
for l in open(sys.argv[1]):
    d=json.loads(l); [d.pop(k,None) for k in ('challengerSeconds','challenger')]; print(json.dumps(d,sort_keys=True))" \
        $H/dev/naming-$name-$which.jsonl | sort > $H/dev/naming-$name-$which.cmp
    done
    if cmp -s $H/dev/naming-$name-named.cmp $H/dev/naming-$name-h2.cmp; then
      echo "NAMING $name: same $(wc -l < $H/dev/naming-$name-h2.cmp) games as $h2cfg (CUDA, all fields but timing and name)"
    else echo "NAMING $name: games differ from $h2cfg  FAIL"; ok=1; fi
  done
  return $ok
}
step naming naming

# matches: stage tier config seeds seed-base level threads
play() {
  local stage=$1 tier=$2 cfg=$3 seeds=$4 base=$5 level=$6 threads=$7
  local out=$G/$stage-$tier-$cfg
  local conf=$H/configs/$cfg.json; [ $cfg = control ] && conf=$H/configs/control-$tier.json
  $SMI --query-gpu=power.draw,utilization.gpu --format=csv,noheader -l 5 >> $out.gpu.csv 2>/dev/null &
  local smi=$!
  $H/bin/blokee-pentobi --blokee $conf --blokee-name $cfg --pentobi $PENTOBI --book $BOOK --mode one-blokee --gtp-processes per-seat \
    --level $level --budget 300 --threads $threads --seeds $seeds --seed-base $base --label h2b-$stage-$tier-$cfg \
    --out $out.jsonl --moves-out $out.moves.jsonl
  local rc=$?
  kill $smi 2>/dev/null
  [ $rc -eq 0 ] && [ "$(wc -l < $out.jsonl)" -eq $((seeds * 4)) ]
}

cp engine-rs/configs/v5.3-nano.json $H/configs/control-nano.json
cp engine-rs/configs/v5.3-lite.json $H/configs/control-lite.json
cp engine-rs/configs/v5.3.json $H/configs/control-base.json
#        tier  level smoke-seed screen-base confirm-base
for spec in "nano 1 106010000 106100000 106400000" "lite 3 106020000 106200000 106500000" "base 5 106030000 106300000 106600000"; do
  set -- $spec; tier=$1; level=$2; smoke=$3; screen=$4; confirm=$5
  step dev-$tier python3 engine-rs/scripts/h2b_calibrate.py tier $tier
  ARMS=$(python3 -c "import json;print(' '.join(json.load(open('$H/arms-$tier.json'))['runnable']))")
  if [ -z "$ARMS" ]; then log "$tier: no arm can run at equal wall time (see $H/arms-$tier.json); no games"; continue; fi
  for arm in $ARMS; do step smoke-$tier-$arm play smoke $tier $arm 1 $smoke $level 4; done
  for cfg in control $ARMS; do step screen-$tier-$cfg play screen $tier $cfg 300 $screen $level 12; done
  step read-screen-$tier $P engine-rs/scripts/h2b_report.py screen $tier
  SEL=$($P -c "import json;print(json.load(open('$H/$tier-screen.json'))['selected'] or '')")
  if [ -n "$SEL" ]; then
    for cfg in control $SEL; do step confirm-$tier-$cfg play confirm $tier $cfg 800 $confirm $level 12; done
    step read-confirm-$tier $P engine-rs/scripts/h2b_report.py confirm $tier
  else log "$tier: no arm cleared the screen; no confirmation (null)"; fi
done

report() {
  $P engine-rs/scripts/h2b_report.py report || return 1
  { echo; echo "Naming identity (development seeds 106,000,000-001):"; grep NAMING $S/naming.log; } >> $H/SUMMARY.txt
  mkdir -p research_paper/hybrid_h2b_runs
  cp $H/SUMMARY.txt $H/chain.log $H/arms-*.json $H/dev/probe-t-*.json $H/dev/backend-*.json $H/dev/calibration-*.json research_paper/hybrid_h2b_runs/ 2>/dev/null
  cp $H/*-screen.json $H/*-confirm.json research_paper/hybrid_h2b_runs/ 2>/dev/null
  local what="screens"; ls $H/*-confirm.json > /dev/null 2>&1 && what="screens and confirmations"
  git add research_paper/v5_hybrid_results.md research_paper/hybrid_h2b_runs &&
  git commit -q -m "Hybrid H2b results: the network at nano, lite and base, $what (generated on the PC by h2b-chain.sh)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
}
step report report
if git push github hybrid-h2b >> $H/chain.log 2>&1; then log "pushed hybrid-h2b to github"
else log "push to github failed; push hybrid-h2b from elsewhere"; echo "NOTE: not pushed" >> $H/SUMMARY.txt; fi
log "H2b CHAIN DONE; summary $H/SUMMARY.txt. Next decisions are Paul's (docs/HYBRID_HANDOFF.md)."
