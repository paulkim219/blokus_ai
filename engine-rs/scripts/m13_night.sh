#!/usr/bin/env bash
# M13, Mac, the whole night without help (rules: research_paper/v6_m13_first_games_preregistered.md). usage (repo root): ORT_DYLIB_PATH=... m13_night.sh
# evening done -> idle timing -> trained network -> new opening at L7 and L8 if any colour switches (+200 seeds once if L7 is within 0.6 of zero) -> root weight in the time left. Nothing new starts after its cut-off; the end is 08:00.
set -u; cd "$(git rev-parse --show-toplevel)"; H=tmp/m13; PY=/Users/paulkim/Blokee-hybrid/tmp/mac/ort-venv/bin/python; C="bash engine-rs/scripts/m13-chain.sh night"
log() { echo "$(date '+%F %T') night: $*" | tee -a $H/chain.log; }; before() { [ "$(date +%s)" -lt "$(date -j -f '%F %T' "2026-12-26 $1" +%s)" ]; }
while ! grep -q 'evening DONE' $H/chain.log; do pgrep -f 'm13-chain.sh evening' > /dev/null || grep -q 'evening DONE' $H/chain.log || { log "FAILED: the evening stopped early"; exit 1; }; sleep 10; done
[ -s $H/timing.txt ] || bash engine-rs/scripts/m13_timing.sh A B C D Ca Cb > $H/timing.txt 2>&1
$C Cb:6:400:130000000 || exit 1
until ssh -o ConnectTimeout=15 blokee-pc 'grep -q " DONE " ~/Blokee-v6/tmp/m13/open/search.log' < /dev/null 2> /dev/null; do before 01:30:00 || { log "FAILED: no opening result by 01:30"; break; }; sleep 60; done
if scp -q blokee-pc:Blokee-v6/tmp/m13/open/result.json $H/opening-result.json && [ "$($PY engine-rs/scripts/m13_opening_config.py)" != none ]; then
  $C O:7:200:132000000 A:7:200:132000000 O:8:35:132010000 A:8:35:132010000 || exit 1
  if [ "$($PY engine-rs/scripts/m13_read.py near O)" = yes ] && before 04:50:00; then log "L7 within 0.6 of zero: 200 more seeds"; $C O:7:200:132000200 A:7:200:132000200 || exit 1; fi
else log "no opening test"; fi
for j in W:6:400:130000000 W:6:400:130000400 A:6:400:130000400; do before 06:40:00 && { $C $j || exit 1; }; done
log "ALL DONE"
