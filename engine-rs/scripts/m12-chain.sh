#!/usr/bin/env bash
# M12 (research_paper/v56_m12_release_and_l9_test_preregistered.md). usage (repo root): ORT_DYLIB_PATH=... bash engine-rs/scripts/m12-chain.sh mac|pc
# Resumable: finished steps leave tmp/m12/steps/<name>.done; a stopped match continues where it was.
set -u
cd "$(git rev-parse --show-toplevel)"; W=$1; H=tmp/m12; S=$H/steps; mkdir -p $S $H/games $H/configs $H/timing
[ -n "${ORT_DYLIB_PATH:-}" ] || { echo "set ORT_DYLIB_PATH"; exit 1; }
PENTOBI=$HOME/src/pentobi-build/pentobi_gtp/pentobi-gtp; BOOK=$HOME/src/pentobi/opening_books/book_classic.blksgf
log() { echo "$(date '+%F %T') $*" | tee -a $H/chain.log; }
step() { local n=$1; shift; [ -f $S/$n.done ] && return 0; log "$n: start"; local t=$(date +%s)
  if "$@" >> $S/$n.log 2>&1; then touch $S/$n.done; log "$n: done in $(( ($(date +%s) - t) / 60 )) min"; else log "$n: FAILED (see $S/$n.log)"; exit 1; fi; }
play() { # <player> <tag> <level> <seeds> <base> <threads> [extra flags]
  local p=$1 tag=$2 lv=$3 n=$4 base=$5 th=$6; shift 6; local cfg=${p%L9} o=$H/games/$p-L$lv-$tag-$base
  $H/bin/blokee-pentobi --blokee $H/configs/$cfg.json --blokee-name $p --pentobi $PENTOBI --book $BOOK --mode one-blokee --gtp-processes per-seat \
    --level $lv --budget 300 --opening-random-plies 0 --threads $th --seeds $n --seed-base $base --label m12-$p-L$lv-$tag --out $o.jsonl --moves-out $o.moves.jsonl "$@" \
  && [ "$(wc -l < $o.jsonl)" -eq $((n * 4)) ]; }
timing() { for r in 1 2 3; do for c in eager compact; do $H/bin/v56_probe tmp/v56r/probe/$c.json < tmp/v56r/probe/timing.jsonl > $H/timing/$c-$r.out || return 1; done; done; }
labels() { $H/bin/m11_pentobi $PENTOBI $BOOK 7 14 $H/labels/moves.jsonl $H/labels/want.jsonl 0 4000000000 $H/labels/L7.jsonl; }
log "chain start on $W ($(git rev-parse --short HEAD))"
if [ $W = mac ]; then
  step timing timing
  step v56-L7-live play v56 live 7 80 121020000 10
  step v56L9-L7-live play v56L9 live 7 80 121020000 10 --proxy-level 9 --proxy-turns 4-8
  step v55e-L8 play v55e rel 8 27 121010000 10
  step v56-L8 play v56 rel 8 27 121010000 10
else
  step labels labels
  for k in 0 1 2 3; do b=$((121000000 + 25 * k)); [ $((k % 2)) = 0 ] && o="v55e v56" || o="v56 v55e"
    for p in $o; do step $p-L7-$k play $p rel 7 25 $b 10; done; done
  step v56-L8 play v56 rel 8 8 121010027 6
  step v55e-L8 play v55e rel 8 8 121010027 6
fi
log "chain DONE"
