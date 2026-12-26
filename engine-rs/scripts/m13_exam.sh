#!/usr/bin/env bash
# Exam of the v5.7 and v6 candidates (research_paper/v57_v6_exam_preregistered.md). usage (repo root): ORT_DYLIB_PATH=... [THREADS=16] m13_exam.sh mac|pc
# Resumable: finished blocks are skipped, a stopped block continues where it was.
set -u; cd "$(git rev-parse --show-toplevel)"; H=tmp/m13; O=(A OD P)
log() { echo "$(date '+%F %T') exam $1: $2" >> $H/chain.log; }
case $1 in mac) lv=7; n=50; base=133000000; blocks=8 ;; pc) lv=8; n=25; base=133010000; blocks=2 ;; *) exit 1 ;; esac
log $1 start
for ((k = 0; k < blocks; k++)); do for j in 0 1 2; do
  nice -n 5 bash engine-rs/scripts/m13-chain.sh night ${O[$(( (j + k) % 3 ))]}:$lv:$n:$((base + n * k)) || { log $1 FAILED; exit 1; }
done; done
log $1 "ALL DONE"
