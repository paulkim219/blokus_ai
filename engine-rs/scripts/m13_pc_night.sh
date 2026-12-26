#!/usr/bin/env bash
# M13, PC, the night of 25 to 26 December without help. usage (repo root): m13_pc_night.sh cpu|gpu
set -u; . engine-rs/scripts/h0-env.sh; H=tmp/m13; P=ml/.venv-hybrid/bin/python; export THREADS=16; C="nice -n 5 bash engine-rs/scripts/m13-chain.sh night"
at() { date -d "2026-12-26 $1" +%s; }; before() { [ "$(date +%s)" -lt "$(at $1)" ]; }; log() { echo "$(date '+%F %T') $*" | tee -a $H/pc.log; }
case $1 in
cpu)
  while pgrep -f m13_search.py > /dev/null; do sleep 20; done
  grep -q ' DONE ' $H/open/search.log || $P engine-rs/scripts/m13_search.py $H/lines.json $(at 00:45) 15 >> $H/open/search.log 2>&1 || log 'cpu: FAILED search result'  # the first process cannot save its result (a bug fixed later); its games are kept
  log "cpu: branched games until 03:30"; PB=$HOME/src/pentobi-build/pentobi_gtp/pentobi-gtp; BK=$HOME/src/pentobi/opening_books/book_classic.blksgf
  for x in "6 25000 61 13" "7 7000 71 3"; do read lv n sd th <<< "$x"
    [ -f $H/br$lv-pos.jsonl ] || $P engine-rs/scripts/m13_positions.py $H/br$lv-pos.jsonl $n $sd $H/open/s?.out || { log "cpu: FAILED positions"; exit 1; }
    nice -n 5 $H/bin/m13_branches $H/configs/turbo.json $H/configs/glance.json $PB $BK $lv $th $H/br$lv-pos.jsonl $H/br$lv.out $(at 03:30) > $H/br$lv.log 2>&1 &
  done; wait; touch $H/branches.done; log "cpu: branched games DONE ($(cat $H/br6.out $H/br7.out | wc -l))"
  $C Cx:6:400:130000000 || log "cpu: FAILED Cx"; $C Ce:6:400:130000000 || log "cpu: FAILED Ce"
  while [ ! -f $H/v6c.ready ] && before 08:00; do sleep 20; done; [ -f $H/v6c.ready ] && { $C Cc:6:400:130000000 || log "cpu: FAILED Cc"; }
  log "cpu: v6 pick: $($P engine-rs/scripts/m13_pick.py v6)"; touch $H/pick.ready
  for b in 0 50 100 150; do before 09:20 && $C P:7:50:$((132000000 + b)); done; log "cpu: ALL DONE" ;;
cpu2)  # takes over from `cpu` at 03:40: a player needs over two hours at L6 here, so the second training goes before the lead to turn 10
  while pgrep -f 'm13-chain.sh night Cx' > /dev/null; do sleep 10; done; $C Cx:6:400:130000000 || log "cpu: FAILED Cx"
  while [ ! -f $H/v6c.ready ] && before 07:00; do sleep 20; done; [ -f $H/v6c.ready ] && { $C Cc:6:400:130000000 || log "cpu: FAILED Cc"; }
  log "cpu: v6 pick: $($P engine-rs/scripts/m13_pick.py v6)"; touch $H/pick.ready
  for b in 0 50 100 150; do before 09:25 && $C P:7:50:$((132000000 + b)); done; log "cpu: ALL DONE" ;;
gpu)
  while [ ! -f $H/branches.done ] || pgrep -f 'm13_train.py improve' > /dev/null; do sleep 10; done; log "gpu: second training"
  $P ml/torch/m13_train.py second --name v6b --mix 0.75 --out v6c --steps 18000 --every 1500 --lr 3e-4 --stop $(at 06:05) > $H/v6c.log 2>&1 || { log "gpu: FAILED second training"; exit 1; }
  $P ml/torch/m13_train.py look --name v6c --lines 12 > $H/look-v6c.log 2>&1; $P ml/torch/m13_train.py export --name v6c --mix 0.75 > $H/export-v6c.log 2>&1 && NAME=v6c $P $H/export_check.py 2>&1 | tail -1 | tee -a $H/pc.log
  cp $H/train/v6c-w0.75.fp32.onnx engine-rs/models/v6c.fp32.onnx && sed 's/v6b.fp32/v6c.fp32/' $H/configs/Cx.json > $H/configs/Cc.json && touch $H/v6c.ready && log "gpu: DONE, $(grep 'later x 0.75' $H/look-v6c.log | cut -c1-400)" || log "gpu: FAILED export" ;;
esac
