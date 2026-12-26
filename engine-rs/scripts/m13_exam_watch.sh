#!/usr/bin/env bash
# Waits for an event of the exam, prints it and exits: first block of each machine, all done, failed, stopped, PC unreachable for 10 minutes. usage: m13_exam_watch.sh <seen file>
seen=$1; touch "$seen"; miss=0; L=/Users/paulkim/Blokee-v6/tmp/m13/chain.log
new() { grep -qxF "$1" "$seen" || { echo "$1" >> "$seen"; echo "$(date +%H:%M) $1"; hit=1; }; }
look() { # <machine> <log lines> <1 if running>
  local f; f=$(grep -m1 -E '133[0-9]{6}: done' <<< "$2"); [ -n "$f" ] && new "$1 first block: $f"
  if grep -q "exam $1: ALL DONE" <<< "$2"; then new "$1 ALL DONE"; elif [ "$3" != 1 ]; then new "$1 stopped after: $(tail -1 <<< "$2")"; fi; }
while :; do hit=0
  look mac "$(cat $L)" "$(pgrep -f 'm13_exam.sh mac' > /dev/null && echo 1)"
  if p=$(ssh -o ConnectTimeout=15 blokee-pc 'pgrep -f "[m]13_exam.sh pc" > /dev/null && echo RUN || echo NO; cat ~/Blokee-v6/tmp/m13/chain.log' < /dev/null 2> /dev/null); then miss=0; look pc "$(tail -n +2 <<< "$p")" "$([ "$(head -1 <<< "$p")" = RUN ] && echo 1)"
  else miss=$((miss + 1)); [ $miss -eq 10 ] && new "pc unreachable since $(date +%H:%M)"; fi
  [ $hit -eq 1 ] && exit 0; sleep 60; done
