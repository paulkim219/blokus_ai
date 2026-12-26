#!/usr/bin/env bash
# M13, PC: wait for the opening search, then play branched games for the second training until the stop time (13 threads against L6 replies, 3 against L7).
# usage (repo root): m13_branch_queue.sh <stop unix s>
set -u; . engine-rs/scripts/h0-env.sh; H=tmp/m13; P=$HOME/src/pentobi-build/pentobi_gtp/pentobi-gtp; B=$HOME/src/pentobi/opening_books/book_classic.blksgf
while pgrep -f m13_search.py > /dev/null; do sleep 20; done
[ $(( $1 - $(date +%s) )) -gt 600 ] || { echo "no time left"; exit 0; }
for x in "6 25000 61 13" "7 7000 71 3"; do set -- "$1" $x
  [ -f $H/br$2-pos.jsonl ] || python3 engine-rs/scripts/m13_positions.py $H/br$2-pos.jsonl $3 $4 $H/open/s?.out || exit 1
  nice -n 5 $H/bin/m13_branches $H/configs/turbo.json $H/configs/glance.json $P $B $2 $5 $H/br$2-pos.jsonl $H/br$2.out $1 > $H/br$2.log 2>&1 &
done; wait; echo "branches finished"
