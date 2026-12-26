#!/usr/bin/env bash
# M13: thinking time a move on turns 4 to 8, idle Mac, one player after the other (they must not share the processor). usage (repo root): m13_timing.sh <player>...
for p in "$@"; do ./tmp/m13/bin/v56_probe tmp/m13/configs/$p.json < tmp/m13/parity/pos12.jsonl | python3 -c "
import sys,json; r=[json.loads(l) for l in sys.stdin]; t=lambda x:(x['us'][0] if isinstance(x['us'],list) else x['us'])/1000; v=sorted(map(t,r)); print('$p', len(v), 'positions, mean', round(sum(v)/len(v)), 'ms, longest', round(v[-1]))"; done
