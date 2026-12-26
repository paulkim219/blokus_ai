#!/usr/bin/env bash
# M13, Mac, the night of 25 to 26 December until 10:00 without help; order of 03:45 (takes over from m13_night2.sh; finished steps are skipped). usage (repo root): ORT_DYLIB_PATH=... m13_night3.sh
set -u; cd "$(git rev-parse --show-toplevel)"; H=tmp/m13; PY=/Users/paulkim/Blokee-hybrid/tmp/mac/ort-venv/bin/python; C="bash engine-rs/scripts/m13-chain.sh night"; R=blokee-pc:Blokee-v6/tmp/m13
log() { echo "$(date '+%F %T') night2: $*" | tee -a $H/chain.log; }; before() { [ "$(date +%s)" -lt "$(date -j -f '%F %T' "2026-12-26 $1" +%s)" ]; }; far() { ssh -o ConnectTimeout=15 blokee-pc "$1" < /dev/null 2> /dev/null; }
while pgrep -f 'm13-chain.sh night O:7' > /dev/null; do sleep 10; done; $C Cb:6:400:130000000 || exit 1; scp -q $H/games/Cb-L6-130000000.* $R/games/
until far 'grep -q " DONE " ~/Blokee-v6/tmp/m13/open/search.log'; do before 01:30:00 || { log "FAILED: no opening result by 01:30"; break; }; sleep 60; done
if scp -q $R/open/result.json $H/opening-result.json && [ "$($PY engine-rs/scripts/m13_opening_config.py)" != none ]; then log "opening: $($PY engine-rs/scripts/m13_opening_config.py) change"; $C O:7:200:132000000 A:7:200:132000000 O:8:35:132010000 A:8:35:132010000 || exit 1
else log "no colour changes its opening"; $C A:7:200:132000000 A:8:35:132010000 || exit 1; fi
$C Db:6:400:130000000 || exit 1; log "v5.7 pick: $($PY engine-rs/scripts/m13_pick.py combo)"
od() { $C OD:7:50:$((132000000 + $1)) || exit 1; }
v6() { [ -f $H/steps/P-L8-132010000.done ] && return 0; before 08:58:00 && far 'test -f ~/Blokee-v6/tmp/m13/pick.ready' && scp -q $R/configs/P.json $H/configs/P.json || return 0; far 'test -f ~/Blokee-v6/engine-rs/models/v6c.fp32.onnx' && scp -q blokee-pc:Blokee-v6/engine-rs/models/v6c.fp32.onnx engine-rs/models/; $C P:8:35:132010000 || exit 1; }
for b in 0 50 100; do before 09:35:00 && od $b; done; v6
before 09:35:00 && od 150; v6
log "ALL DONE"
