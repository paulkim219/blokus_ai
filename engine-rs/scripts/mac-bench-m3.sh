#!/usr/bin/env bash
# Mac benchmark M3 (research_paper/v5_hybrid_preregistered.md, "Mac benchmark M3"): break-even levels of N-R100, L-R100
# and B-RI with the network on the Mac's CPU, plus a one-game-at-a-time timing check. Needs ORT_DYLIB_PATH.
# usage (repo root): ORT_DYLIB_PATH=<libonnxruntime.dylib> nohup bash engine-rs/scripts/mac-bench-m3.sh >> tmp/mac-bench/m3.log 2>&1 &
set -u
cd "$(git rev-parse --show-toplevel)"
[ -n "${ORT_DYLIB_PATH:-}" ] || { echo "set ORT_DYLIB_PATH"; exit 1; }
M=tmp/mac-bench; BIN=$M/bin; mkdir -p $BIN $M/timing; [ -e tmp/v53 ] || ln -s /Users/paulkim/Blokee/tmp/v53 tmp/v53
cp engine-rs/target-ort/release/blokee-pentobi $BIN/; git rev-parse HEAD > $BIN/COMMIT
PENTOBI=$HOME/src/pentobi-build/pentobi_gtp/pentobi-gtp; BOOK=$HOME/src/pentobi/opening_books/book_classic.blksgf
cpu() { python3 - "$1" "$2" <<'PY'
import json, sys
c = json.load(open(sys.argv[1])); n = c.get("native", {}).get("net")
if n: n["evaluator"]["device"] = "cpu"; n["evaluator"]["threads"] = 1
json.dump(c, open(sys.argv[2], "w"), indent=1)
PY
}
for a in N-R100 L-R100 B-RI; do cpu $M/configs/$a.json $M/configs/$a-cpu.json; done
# 1. timing check: one seed, one game at a time, idle Mac
tcheck() { # <name> <config> <level>
  [ -s $M/timing/$1.jsonl ] && return
  $BIN/blokee-pentobi --blokee $2 --pentobi $PENTOBI --book $BOOK --mode one-blokee --gtp-processes per-seat --level $3 \
    --budget 300 --threads 1 --seeds 1 --seed-base 108090000 --label m3-timing-$1 --out $M/timing/$1.jsonl \
    --moves-out $M/timing/$1.moves.jsonl > /dev/null 2>&1
}
tcheck v5.3-nano engine-rs/configs/v5.3-nano.json 1; tcheck N-R100 $M/configs/N-R100-cpu.json 1
tcheck v5.3-lite engine-rs/configs/v5.3-lite.json 3; tcheck L-R100 $M/configs/L-R100-cpu.json 3
tcheck v5.3 engine-rs/configs/v5.3.json 5;            tcheck B-RI $M/configs/B-RI-cpu.json 5
echo "timing check done $(date '+%F %T')"
# 2. the ladder: start anchors, then extend until bracketed (prereg)
adv() { python3 -c "
import json,sys
g=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]
print(sum(x['scores'][x['seat']]-(sum(x['scores'].values())-x['scores'][x['seat']])/3 for x in g)/len(g))" "$1"; }
ladder() { # <name> <config> <seed-base> <levels...>
  local name=$1 cfg=$2 sb=$3; shift 3; local levels="$*"
  while :; do
    for k in $levels; do
      local n=200; [ $k -ge 6 ] && n=100
      local f=tmp/bench/$name/vs-L$k.jsonl
      [ -f $f ] && [ "$(wc -l < $f)" -eq $((n * 4)) ] && continue
      bash engine-rs/scripts/bench.sh $cfg $name "$k" $n $sb 10 $BIN > /dev/null
    done
    local lo=${levels%% *} hi=${levels##* }
    local alo=$(adv tmp/bench/$name/vs-L$lo.jsonl) ahi=$(adv tmp/bench/$name/vs-L$hi.jsonl)
    echo "$name: L$lo $alo, L$hi $ahi"
    if python3 -c "import sys;sys.exit(0 if float('$ahi')>0 else 1)" && [ $hi -lt 9 ]; then levels="$levels $((hi + 1))"
    elif python3 -c "import sys;sys.exit(0 if float('$alo')<0 else 1)" && [ $lo -gt 1 ]; then levels="$((lo - 1)) $levels"
    else break; fi
  done
  python3 engine-rs/scripts/v53_report.py --bench tmp/v53 --engine $name tmp/bench/$name > tmp/bench/$name/bench.md 2>&1
  echo "$name done $(date '+%F %T'): levels $levels"
}
ladder m3-N-R100 $M/configs/N-R100-cpu.json 108200000 3 4 5
ladder m3-L-R100 $M/configs/L-R100-cpu.json 108300000 4 5 6
ladder m3-B-RI $M/configs/B-RI-cpu.json 108400000 5 6 7
echo "M3 DONE $(date '+%F %T')"
