#!/usr/bin/env bash
# Queue stage "h5b" (GPU-share mixes per tier, plan §4b): needs session work before it can run. This stub stops the
# queue cleanly (exit 3). What to build and decide is in docs/HYBRID_HANDOFF.md, "H5b".
set -u
cd "$(git rev-parse --show-toplevel)"
mkdir -p tmp/h5b
cat > tmp/h5b/SUMMARY.txt <<'TXT'
H5b: session work needed (not automated). Before it can run: (1) its prereg (mixes per tier, the calibration search
over iteration counts for "no stronger than CPU-only", non-inferiority at -0.5 on 800 fresh seeds); (2) the engine's
mix settings and the Auto calibration (time CPU iterations and GPU calls at a few batch sizes, pick the fastest mix);
(3) a chain in the style of h3a-chain.sh. See docs/HYBRID_HANDOFF.md, "H5b".
TXT
cat tmp/h5b/SUMMARY.txt
exit 3
