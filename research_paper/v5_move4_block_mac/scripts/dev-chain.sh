#!/usr/bin/env bash
set -u
cd /Users/paulkim/Blokee-move4
L=tmp/m4b/dev-chain.log
log() { echo "$(date '+%F %T') $*" >> $L; }
log "identity b start"
bash tmp/m4b/play.sh arm identity-b 300 108581000 6 tmp/m4b/identity/b.only > tmp/m4b/identity/b.log 2>&1 || { log "identity b harness failed"; exit 1; }
python3 -I - <<'PY' >> $L || { log "IDENTITY B FAILED; stopping"; exit 1; }
import json, sys
a = {(g['seed'], g['seat']): g['moves'] for g in map(json.loads, open('tmp/m4b/games/identity-b.moves.jsonl'))}
o = {(g['seed'], g['seat']): g['moves'] for g in map(json.loads, open('/Users/paulkim/Blokee-hybrid/tmp/mac-m6/games/screen-pro-control.moves.jsonl'))}
ok = len(a) == 8 and all(a[k] == o[k] for k in a)
print(f"identity b: {len(a)} games, all equal: {ok}")
sys.exit(0 if ok else 1)
PY
log "identity b passed"
for r in M1:108010000 M4:108510000 M6:108581000; do
  n=${r%%:*} base=${r##*:}
  log "D arm $n start"
  bash tmp/m4b/play.sh arm D-arm-$n 300 $base 6 tmp/m4b/probe/D-$n.only > tmp/m4b/D-arm-$n.log 2>&1 || { log "D arm $n failed"; exit 1; }
  log "D arm $n done ($(wc -l < tmp/m4b/games/D-arm-$n.jsonl) games)"
done
log "DEV CHAIN DONE"
