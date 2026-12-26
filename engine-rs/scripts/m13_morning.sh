#!/usr/bin/env bash
# M13, Mac, after m13_night3.sh: one more block of v6 at L7, seeds 132,000,150-199 (the PC plays 0, 50 and perhaps 100). Starts only before 09:37, so that it ends before 10:00. usage (repo root): ORT_DYLIB_PATH=... m13_morning.sh
set -u; cd "$(git rev-parse --show-toplevel)"; H=tmp/m13
until grep -q "night2: ALL DONE" $H/chain.log; do pgrep -f m13_night3.sh > /dev/null || exit 1; sleep 10; done
if [ "$(date +%s)" -lt "$(date -j -f '%F %T' '2026-12-26 09:37:00' +%s)" ]; then bash engine-rs/scripts/m13-chain.sh night P:7:50:132000150 || exit 1; fi
echo "$(date '+%F %T') morning: ALL DONE" >> $H/chain.log
