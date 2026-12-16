#!/usr/bin/env bash
# play <config-name> <label> <seeds> <seed-base> <threads> [only-file]   (bash: options are separate words)
set -u
cd /Users/paulkim/Blokee-move4
export ORT_DYLIB_PATH=/Users/paulkim/Blokee-hybrid/tmp/mac/ort-venv/lib/python3.12/site-packages/onnxruntime/capi/libonnxruntime.1.31.1.dylib
cfg=$1 label=$2 seeds=$3 base=$4 threads=$5 only=${6:-}
extra=(); [ -n "$only" ] && extra=(--only "$only")
exec engine-rs/target-ort/release/blokee-pentobi --blokee tmp/m4b/configs/$cfg.json --blokee-name $cfg \
  --pentobi "$HOME/src/pentobi-build/pentobi_gtp/pentobi-gtp" --book "$HOME/src/pentobi/opening_books/book_classic.blksgf" \
  --mode one-blokee --gtp-processes per-seat --level 7 --budget 300 --threads $threads --seeds $seeds --seed-base $base \
  "${extra[@]}" --label m4b-$label --out tmp/m4b/games/$label.jsonl --moves-out tmp/m4b/games/$label.moves.jsonl
