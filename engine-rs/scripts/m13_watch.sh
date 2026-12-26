#!/usr/bin/env bash
# M13 watcher: waits until something new happens on the Mac or the PC, prints it and exits. usage: m13_watch.sh <seen file>
# Reports each of these once: chain done/failed/stopped, Mac memory under 8%, PC search stage/done/crash, PC training done/crash, PC branches done/crash, PC unreachable for 5 minutes.
seen=$1; touch "$seen"; miss=0; R=/Users/paulkim/Blokee-v6/tmp/m13
new() { grep -qxF "$1" "$seen" || { echo "$1" >> "$seen"; echo "$1"; hit=1; }; }
while :; do
  hit=0
  while IFS= read -r l; do new "mac: $l"; done < <(grep -E 'DONE|FAILED' $R/chain.log)
  pgrep -f 'm13-chain.sh|m13_night[23].sh' > /dev/null || grep -qE 'ALL DONE|FAILED' $R/chain.log || new "mac: chain not running after: $(tail -1 $R/chain.log)"
  free=$(memory_pressure -Q | grep -oE '[0-9]+%' | tail -1 | tr -d %); [ "${free:-100}" -lt 8 ] && new "mac: memory low ($(date +%H)h)"
  if p=$(ssh -o ConnectTimeout=15 blokee-pc 'cd ~/Blokee-v6/tmp/m13; grep -hE "stage|DONE|Error|error|failed" open/search.log | cut -c1-600 | sed "s/^/search: /"; pgrep -f m13_search.py >/dev/null || grep -q DONE open/search.log || echo "search: not running"
      [ -f pc.log ] && grep -E "DONE|FAILED|pick|largest" pc.log | cut -c1-420; grep -hE "FAILED" chain.log 2>/dev/null; grep -hE "DONE|Error" improve.log | sed "s/^/improve: /"; pgrep -f "m13_pc_night.sh cpu" >/dev/null || grep -q "cpu: ALL DONE" pc.log || echo "cpu lane: not running"; pgrep -f "m13_pc_night.sh gpu" >/dev/null || grep -q "gpu: DONE" pc.log || echo "gpu lane: not running"
      for f in v6*.log; do n=${f%.log}; grep -hE "best step|Error|Killed" $f | sed "s/^/$n: /"; pgrep -f "(name|out) $n( |\$)" >/dev/null || grep -q "best step" $f || echo "$n: not running"; done
      for f in br*.log; do [ -f $f ] || continue; grep -hE "DONE|panicked|Error" $f | sed "s/^/${f%.log}: /"; done' < /dev/null 2>/dev/null); then
    miss=0; while IFS= read -r l; do [ -n "$l" ] && new "pc: $l"; done <<< "$p"
  else miss=$((miss + 1)); [ $miss -eq 5 ] && new "pc: unreachable since $(date +%H:%M)"; fi
  [ $hit -eq 1 ] && exit 0; sleep 60
done
