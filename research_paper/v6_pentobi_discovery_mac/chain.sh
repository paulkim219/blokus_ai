#!/bin/bash
set -u
cd /Users/paulkim/.codex/worktrees/opponent-replay/Blokee
T=tmp/v6-pentobi; O=$T/out; mkdir -p $O
export VECLIB_MAXIMUM_THREADS=3 OPENBLAS_NUM_THREADS=3 OMP_NUM_THREADS=3
log() { echo "$(date '+%F %T') $*" >> $T/chain.log; }
log "start (code $(git rev-parse --short HEAD))"
python3 ml/v6_pentobi_discovery.py fixed $T/d57 $O > $T/fixed.log 2>&1 &
for p in "0 4" "1 5" "2 6" "3 7"; do python3 ml/v6_pentobi_discovery.py em $T/d57 $O $p > $T/em-${p// /-}.log 2>&1 & done
wait
for r in 0 1 2 3 4 5 6 7; do [ -s $O/em-r$r.npz ] || { log "restart $r failed"; exit 1; }; done
[ -s $O/fixed.npz ] || { log "fixed failed"; exit 1; }
log "fits done"
python3 ml/v6_pentobi_discovery.py evaluate $T/d57 $O > $T/evaluate.log 2>&1 || { log "evaluate failed"; exit 1; }
log "CHAIN DONE"
