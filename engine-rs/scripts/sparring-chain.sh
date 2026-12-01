#!/usr/bin/env bash
# Sparring benchmark validation (research_paper/v5_hybrid_preregistered.md, "Sparring benchmark validation"; Paul,
# 2026-11-30): every arm with a Pentobi paired difference, and its tier's control, as the lone seat against three copies
# of a fixed Blokee opponent (field S-NO: N-NO, network-only; field S-T: v5.5e-turbo), 100 seeds x 4 rotations per
# config (blokee-match: the challenger is the lone seat, rotated through the four seats). Runs beside the queue on spare
# capacity: at most 4 threads (3 for pro configs) and only while at least 6 GB are available. Not part of the queue.
#   tmux new-session -d -s spar "bash engine-rs/scripts/sparring-chain.sh; exec bash"
# Resumable per config (a config interrupted mid-run is replayed from its start; blokee-match does not resume).
set -u
cd "$(git rev-parse --show-toplevel)"
H=tmp/spar
source engine-rs/scripts/hq_lib.sh
log "chain start ($(git rev-parse --short HEAD))"
[ -f $H/bin/blokee-match ] || cp tmp/h2b/bin/blokee-match tmp/h2b/bin/COMMIT $H/bin/
cp tmp/h2/configs/T-R50.json $H/configs/H2-T-R50.json; cp tmp/h2/configs/T-R100.json $H/configs/H2-T-R100.json
cp tmp/h2/configs/T-RI.json $H/configs/H2-T-RI.json; cp tmp/h2/configs/P-R50.json $H/configs/H2-P-R50.json
cp tmp/h2/configs/P-RI.json $H/configs/H2-P-RI.json; cp tmp/h2b/configs/N-NO.json $H/configs/H2b-N-NO.json
cp tmp/h2c/configs/N-R100.json $H/configs/H2c-N-R100.json; cp tmp/h2b/configs/L-R100.json $H/configs/H2b-L-R100.json
cp tmp/h2b/configs/L-NO.json $H/configs/H2b-L-NO.json; cp tmp/h2c/configs/L-R100.json $H/configs/H2c-L-R100.json
cp tmp/h2b/configs/B-R100.json $H/configs/H2b-B-R100.json; cp tmp/h2b/configs/B-RI.json $H/configs/H2b-B-RI.json
cp engine-rs/configs/v5.3-turbo.json $H/configs/C-turbo.json; cp tmp/h2/configs/control-pro.json $H/configs/C-pro.json
cp engine-rs/configs/v5.3-nano.json $H/configs/C-nano.json; cp engine-rs/configs/v5.3-lite.json $H/configs/C-lite.json
cp engine-rs/configs/v5.3.json $H/configs/C-base.json; cp engine-rs/configs/v5.5e-pro.json $H/configs/C-pblend.json
declare -A FIELD=([S-NO]=$H/configs/H2b-N-NO.json [S-T]=engine-rs/configs/v5.5e-turbo.json)
declare -A BASE=([turbo]=107700000 [pro]=107710000 [nano]=107720000 [lite]=107730000 [base]=107740000 [pblend]=107750000)
wait_memory() { # at least 6 GB available before starting a run (the queue must not run out of memory)
  while [ "$(free -m | awk '/Mem:/{print $7}')" -lt 6144 ]; do log "waiting for memory ($(free -m | awk '/Mem:/{print $7}') MB available)"; sleep 300; done
}
spar() { # <field> <tier> <config-name> <threads>
  local field=$1 tier=$2 cfg=$3 threads=$4 out=$G/$1-$3
  wait_memory
  rm -f $out.jsonl
  local t0=$(date +%s)
  /usr/bin/time -v -o $out.time $H/bin/blokee-match --challenger $H/configs/$cfg.json --champion ${FIELD[$field]} --seeds 100 \
    --seed-base ${BASE[$tier]} --budget 300 --threads $threads --label spar-$field-$cfg --out $out.jsonl > $out.log 2>&1 || return 1
  echo "{\"field\":\"$field\",\"config\":\"$cfg\",\"tier\":\"$tier\",\"threads\":$threads,\"seconds\":$(( $(date +%s) - t0 )),\"games\":$(wc -l < $out.jsonl),\"maxRssKB\":$(awk '/Maximum resident/{print $NF}' $out.time)}" > $out.meta.json
  [ "$(wc -l < $out.jsonl)" -eq 400 ]
}
for field in S-NO S-T; do
  for spec in "nano C-nano H2b-N-NO H2c-N-R100" "lite C-lite H2b-L-R100 H2b-L-NO H2c-L-R100" "base C-base H2b-B-R100 H2b-B-RI" \
              "turbo C-turbo H2-T-R50 H2-T-R100 H2-T-RI"; do
    set -- $spec; tier=$1; shift
    for cfg in "$@"; do step $field-$cfg spar $field $tier $cfg 4; done
  done
  for cfg in C-pro H2-P-R50 H2-P-RI; do step $field-$cfg spar $field pro $cfg 3; done
done
# The pro blend arm joins once its Pentobi screen is read (queue stage pblend).
until [ -f tmp/pblend/pro-screen.json ]; do sleep 600; done
for field in S-NO S-T; do for cfg in C-pblend PB-P-R100I; do
  [ -f $H/configs/PB-P-R100I.json ] || cp tmp/pblend/configs/P-R100I.json $H/configs/PB-P-R100I.json
  step $field-$cfg spar $field pblend $cfg 3
done; done
report() {
  $P engine-rs/scripts/sparring_report.py || return 1
  mkdir -p research_paper/sparring_runs && cp $H/report.md $H/report.json $H/chain.log $H/games/*.meta.json research_paper/sparring_runs/ &&
  git add research_paper/sparring_runs && git commit -q -m "Sparring benchmark validation results (generated on the PC by sparring-chain.sh; not pushed)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
}
step report report
log "sparring DONE"
