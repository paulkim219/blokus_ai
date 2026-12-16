#!/bin/bash
set -u
cd /Users/paulkim/.codex/worktrees/opponent-replay/Blokee
export PATH=~/.rustup/toolchains/stable-aarch64-apple-darwin/bin:$PATH
T=tmp/v6-learned
log() { echo "$(date '+%F %T') $*" >> $T/chain.log; }
for F in A128 B128 C128 D128 A32 A64 A256; do
  log "$F start"
  python3 engine-rs/scripts/v6_opponent_replay.py --transfer --learned $T/fits/$F.json --workers 12 \
    --seed-base 152000000 --seeds 1024 --out $T/run-$F > $T/run-$F.log 2>&1 || { log "$F failed"; exit 1; }
  log "$F done"
done
log "CHAIN DONE"
