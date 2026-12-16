#!/bin/bash
set -u
cd /Users/paulkim/.codex/worktrees/opponent-replay/Blokee
export PATH=~/.rustup/toolchains/stable-aarch64-apple-darwin/bin:$PATH
T=tmp/v6-unlab; B=engine-rs/target/release/examples
log() { echo "$(date '+%F %T') $*" >> $T/chain.log; }
log "start"
for i in 1 2 3 4; do
  base=$((154000000 + (i - 1) * 1000)); S=$T/S$i
  $B/v6_league_games $base 256 $S 2>> $T/chain.log
  for k in 0 1 2; do $B/n11_features 12 $S/f$k $S/policy-$k.moves.jsonl > /dev/null 2>&1; done
  python3 ml/v6_fit_unlabelled_family.py merge $S >> $T/chain.log
  $B/n11_features 12 $S/fall $S/all.moves.jsonl > /dev/null 2>&1
  python3 ml/v6_fit_learned_family.py $S $base 256 $T/L$i.json --check-dir tmp/v6-learned-feas > $T/L$i.fit.log 2>&1 || { log "L$i fit failed"; exit 1; }
done
log "samples and labelled fits done; EM start"
for i in 1 2 3 4; do python3 ml/v6_fit_unlabelled_family.py fit $T/S$i $T/U$i.json > $T/U$i.fit.log 2>&1 & done
wait
for i in 1 2 3 4; do [ -s $T/U$i.json ] || { log "U$i fit failed"; exit 1; }; done
log "EM done"
for F in U1 U2 U3 U4 L1 L2 L3 L4 U1-low; do
  M=$T/$F.json; [ $F = U1-low ] && M=$T/U1.low.json
  log "$F replay start"
  python3 engine-rs/scripts/v6_opponent_replay.py --transfer --learned $M --workers 12 \
    --seed-base 155000000 --seeds 1024 --out $T/run-$F > $T/run-$F.log 2>&1 || { log "$F replay failed"; exit 1; }
  log "$F replay done"
done
log "CHAIN DONE"
