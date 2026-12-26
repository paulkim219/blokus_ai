#!/usr/bin/env bash
# Waits for an event of the exam on the Mac alone, prints it and exits: L7 done, L8 done, failed, stopped. usage: m13_exam_watch_mac.sh <seen file>
seen=$1; touch "$seen"; L=/Users/paulkim/Blokee-v6/tmp/m13/chain.log
new() { grep -qxF "$1" "$seen" || { echo "$1" >> "$seen"; echo "$(date +%H:%M) $1"; hit=1; }; }
while :; do hit=0
  while IFS= read -r l; do new "$l"; done < <(grep -E 'exam (mac|rest): (ALL DONE|FAILED)' $L)
  pgrep -f 'm13_exam.sh mac|m13_exam_rest.sh' > /dev/null || grep -q 'exam rest: ALL DONE' $L || new "stopped after: $(tail -1 $L)"
  [ $hit -eq 1 ] && exit 0; sleep 60; done
