#!/usr/bin/env bash
# M13 (research_paper/v6_m13_first_games_preregistered.md), Mac. usage (repo root): ORT_DYLIB_PATH=... bash engine-rs/scripts/m13-chain.sh evening|night
# Resumable: finished steps leave tmp/m13/steps/<name>.done; a stopped match continues where it was.
set -u
cd "$(git rev-parse --show-toplevel)"; H=tmp/m13; S=$H/steps; mkdir -p $S $H/games
[ -n "${ORT_DYLIB_PATH:-}" ] || { echo "set ORT_DYLIB_PATH"; exit 1; }
PENTOBI=$HOME/src/pentobi-build/pentobi_gtp/pentobi-gtp; BOOK=$HOME/src/pentobi/opening_books/book_classic.blksgf
log() { echo "$(date '+%F %T') $*" | tee -a $H/chain.log; }
step() { local n=$1; shift; [ -f $S/$n.done ] && return 0; log "$n: start"; local t=$(date +%s)
  if "$@" >> $S/$n.log 2>&1; then touch $S/$n.done; log "$n: done in $(( ($(date +%s) - t) / 60 )) min"; else log "$n: FAILED (see $S/$n.log)"; exit 1; fi; }
play() { # <player> <level> <seeds> <base>
  local p=$1 lv=$2 n=$3 base=$4 o=$H/games/$1-L$2-$4
  $H/bin/blokee-pentobi --blokee $H/configs/$p.json --blokee-name $p --pentobi $PENTOBI --book $BOOK --mode one-blokee --gtp-processes per-seat \
    --level $lv --budget 300 --opening-random-plies 0 --threads ${THREADS:-10} --seeds $n --seed-base $base --label m13-$p-L$lv --out $o.jsonl --moves-out $o.moves.jsonl \
  && [ "$(wc -l < $o.jsonl)" -eq $((n * 4)) ]; }
case $1 in
evening) # four players, 400 paired seeds, in blocks of 50 with a rotating order
  log "evening start ($(git rev-parse --short HEAD))"; O=(A B C D)
  for k in 0 1 2 3 4 5 6 7; do for j in 0 1 2 3; do p=${O[$(( (j + k) % 4 ))]}; step $p-L6-$k play $p 6 50 $((130000000 + 50 * k)); done; done
  log "evening DONE" ;;
night) shift; log "night: $*"; for j in "$@"; do IFS=: read p lv n base <<< "$j"; step $p-L$lv-$base play $p $lv $n $base; done; log "night DONE" ;;
esac
