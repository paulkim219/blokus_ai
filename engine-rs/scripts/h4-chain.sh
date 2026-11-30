#!/usr/bin/env bash
# Queue stage "h4" (research_paper/v5_hybrid_preregistered.md, "Queue stage 4: H4"): expert iteration aimed at pro
# strength. Three generations: hybrid self-play (v5.5e-turbo and the best pro, each with the current network), then the
# network retrained with a warm start, the self-play visits training the head the search uses (teacher, head 1). The
# networks are scored afterwards inside the best pro config against it (no per-generation gate). Resumable (tmp/h4).
set -u
cd "$(git rev-parse --show-toplevel)"
H=tmp/h4
source engine-rs/scripts/hq_lib.sh
[ -f $S/report.done ] || echo "h4 running since $(date '+%F %T'); steps in $H/chain.log" > $H/SUMMARY.txt
log "chain start ($(git rev-parse --short HEAD))"
step build build_pin
[ -f $H/configs/control.json ] || cp "$(best_pro config)" $H/configs/control.json
C=tmp/h1/cache
with_model() { # <in.json> <model.onnx> <out.json>
  python3 -c "import json,sys;c=json.load(open(sys.argv[1]));c['native']['net']['evaluator']['model']=sys.argv[2];json.dump(c,open(sys.argv[3],'w'),indent=1)" "$1" "$2" "$3"
}
MODEL=engine-rs/models/v5.5e-net.fp32.onnx; CKPT=tmp/h1/train/h1-A.pt; EXPERT=""
for g in 1 2 3; do
  mkdir -p $H/gen$g
  with_model engine-rs/configs/v5.5e-turbo.json $MODEL $H/gen$g/sp-turbo.json
  with_model $H/configs/control.json $MODEL $H/gen$g/sp-pro.json
  step sp-turbo-$g $H/bin/blokee-selfplay --config $H/gen$g/sp-turbo.json --games 6000 --budget 300 --threads 16 \
    --seed-base $((107000000 + 100000 * g)) --format v3 --out $H/gen$g/sp-turbo
  step sp-pro-$g $H/bin/blokee-selfplay --config $H/gen$g/sp-pro.json --games 1200 --budget 300 --threads 10 \
    --seed-base $((107050000 + 100000 * g)) --format v3 --out $H/gen$g/sp-pro
  step check-$g $P ml/torch/h1_check_v3.py $H/gen$g/sp-turbo $H/gen$g/sp-pro
  step cache-$g bash -c "rm -rf $H/cache-$g && $P ml/torch/h1_data.py build --out $H/cache-$g --kind selfplay --runs $H/gen$g/sp-turbo $H/gen$g/sp-pro"
  EXPERT="$EXPERT $H/cache-$g"
  step train-$g $P ml/torch/train_v3.py --selfplay $C/turbo $C/pro --teacher $C/L7 $C/L8 --expert $EXPERT --init $CKPT \
    --steps 15000 --name h4-g$g --out $H/train
  step export-$g $P ml/torch/onnx_export_v3.py --checkpoint $H/train/h4-g$g.pt --out $H/onnx/h4-g$g
  MODEL=$H/onnx/h4-g$g.fp32.onnx; CKPT=$H/train/h4-g$g.pt
done

# Scoring afterwards: each generation's network inside the best pro config (same iterationScale: same network cost),
# against that config, 300 seeds at level 7; the best cleared generation is confirmed on 800 fresh seeds.
for g in 1 2 3; do with_model $H/configs/control.json $H/onnx/h4-g$g.fp32.onnx $H/configs/G$g.json; done
for cfg in control G1 G2 G3; do step screen-$cfg play screen pro $cfg 300 107500000 7 7; done
step read-screen $P engine-rs/scripts/hq_tools.py screen $H pro G1 G2 G3
SEL=$($P -c "import json;print(json.load(open('$H/pro-screen.json'))['selected'] or '')")
if [ -n "$SEL" ]; then
  for cfg in control $SEL; do step confirm-$cfg play confirm pro $cfg 800 107510000 7 7; done
  step read-confirm $P engine-rs/scripts/hq_tools.py confirm $H pro
  if $P -c "import json,sys;sys.exit(0 if json.load(open('$H/pro-confirm.json'))['pass'] else 1)"; then
    set_best_pro h4-$SEL $H/configs/$SEL.json "h4 confirmation vs the previous best pro"
    log "new best pro: h4-$SEL (candidate; Paul names)"
    bench_pro h4-$SEL $H/configs/$SEL.json
  fi
else log "no generation cleared; no confirmation (null)"; fi
report() {
  $P - > $H/extra.md <<'PY'
import json, glob
print("**Training per generation** (warm start, 15,000 steps, selection by validation loss):\n")
print("| Generation | Best step | Best val loss | Expert caches |")
print("|---|---:|---:|---|")
for g in (1, 2, 3):
    try:
        m = json.load(open(f"tmp/h4/train/h4-g{g}.json"))
        print(f"| {g} | {m['bestStep']:,} | {m['bestValLoss']:.4f} | {', '.join(m['expert'])} |")
    except OSError:
        print(f"| {g} | not run | | |")
PY
  $P engine-rs/scripts/hq_tools.py report $H "Queue stage 4: H4, expert iteration aimed at pro" H4 pro:7:best-pro &&
  commit_results hybrid_h4_runs "Hybrid queue stage 4 (H4) results, generated on the PC"
}
step report report
log "h4 DONE"
