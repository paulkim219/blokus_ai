#!/usr/bin/env bash
# The hybrid line's master queue on the PC (approved by Paul on 2026-11-30: "Let's run all of the next experiments on
# the PC, we can queue them after the other tiers are done"). Runs the stage chains in order; each chain is resumable
# with its own .done markers, and a finished stage leaves tmp/queue/<stage>.done.
#
#   relaunch after a reboot (from ~/Blokee-hybrid):
#   tmux new-session -d -s queue "bash engine-rs/scripts/hybrid-queue.sh; exec bash"
#
# Each stage script is copied to tmp/queue/run-<stage>.sh before it runs, so pulling new commits never edits a running
# script. A stage whose script is missing, or that exits with code 3 ("session work needed"), stops the queue cleanly
# with the reason in tmp/queue/SUMMARY.txt and docs/HYBRID_HANDOFF.md saying what to build. Exit code 1 = a failure.
set -u
cd "$(git rev-parse --show-toplevel)"
Q=tmp/queue; mkdir -p $Q
# Run from a copy, so a git pull can never edit this script while it runs.
if [ "${QUEUE_COPY:-}" != 1 ]; then cp engine-rs/scripts/hybrid-queue.sh $Q/master.sh; QUEUE_COPY=1 exec bash $Q/master.sh; fi
STAGES=(
  "h2b|engine-rs/scripts/h2b-chain.sh|tmp/h2b/SUMMARY.txt|the network at nano, lite, base (H2b)"
  "pblend|engine-rs/scripts/pblend-chain.sh|tmp/pblend/SUMMARY.txt|pro blend arm P-R100I vs v5.5e-pro"
  "h3a|engine-rs/scripts/h3a-chain.sh|tmp/h3a/SUMMARY.txt|H3a: network value at interior nodes"
  "h4|engine-rs/scripts/h4-chain.sh|tmp/h4/SUMMARY.txt|H4: expert iteration"
  "h5b|engine-rs/scripts/h5b-chain.sh|tmp/h5b/SUMMARY.txt|H5b: GPU-share mixes per tier"
  "ultra|engine-rs/scripts/ultra-chain.sh|tmp/ultra/SUMMARY.txt|ultra with the network (memory-guarded)"
)
log() { echo "$(date '+%F %T') $*" | tee -a $Q/queue.log; }
summary() { # rewrite the top-level summary: one line per stage (local variables: the main loop's must survive)
  local s name script sum what state
  {
    echo "Hybrid queue on the PC, $(date '+%F %T'), branch $(git rev-parse --abbrev-ref HEAD) at $(git rev-parse --short HEAD)"
    echo "relaunch: tmux new-session -d -s queue \"bash engine-rs/scripts/hybrid-queue.sh; exec bash\""
    for s in "${STAGES[@]}"; do
      IFS='|' read -r name script sum what <<< "$s"
      if [ -f $Q/$name.done ]; then state="done"; elif [ -f $Q/$name.state ]; then state=$(cat $Q/$name.state); else state="queued"; fi
      echo "- $name ($what): $state"
      [ -f $Q/$name.headline ] && sed 's/^/    /' $Q/$name.headline
    done
  } > $Q/SUMMARY.txt
}
log "queue start ($(git rev-parse --short HEAD))"
summary
for s in "${STAGES[@]}"; do
  IFS='|' read -r name script sum what <<< "$s"
  [ -f $Q/$name.done ] && continue
  if [ ! -f "$script" ]; then
    echo "stopped: session work needed ($script not written yet; see docs/HYBRID_HANDOFF.md)" > $Q/$name.state
    log "$name: $script missing; queue stops (session work needed)"; summary; exit 0
  fi
  cp "$script" $Q/run-$name.sh
  echo "running since $(date '+%F %T')" > $Q/$name.state; summary
  log "$name: start"
  bash $Q/run-$name.sh
  rc=$?
  [ -f "$sum" ] && grep -E "Pass|pass|Fail|fail|cleared|Selected|null|infeasible|NAMING|FAILED|session work" "$sum" | head -12 > $Q/$name.headline
  if [ $rc -eq 0 ]; then
    touch $Q/$name.done; rm -f $Q/$name.state; log "$name: done"
    git push github "$(git rev-parse --abbrev-ref HEAD)" >> $Q/queue.log 2>&1 && log "pushed" || log "push failed"
  elif [ $rc -eq 3 ]; then
    echo "stopped: session work needed (see $sum and docs/HYBRID_HANDOFF.md)" > $Q/$name.state
    log "$name: stopped for session work"; summary; exit 0
  else
    echo "FAILED (exit $rc; see $sum)" > $Q/$name.state; log "$name: FAILED"; summary; exit 1
  fi
  summary
done
log "queue finished"
summary
