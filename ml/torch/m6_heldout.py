"""Mac M6 (canvas item 4): held-out losses of network-v3 checkpoints on fixed test games (split 2, never trained on).

    python ml/torch/m6_heldout.py --device mps --out tmp/mac-m6/heldout.json \
        --checkpoints h1-A=tmp/mac-m6/init/h1-A.pt G1=tmp/mac-m6/init/h4-g1.pt GM=tmp/mac-m6/train/m6-gm.pt \
        --teacher tmp/mac-m6/cache/L7 --expert tmp/mac-m6/cache/cache-1-pro tmp/mac-m6/cache/cache-1-turbo

Per corpus and checkpoint: the L7 teacher loss (head 1 on Pentobi's move) and the pro / turbo visit-target loss
(head 1 on the H4 generation-1 searches' root visits), with top-1 agreement. Descriptive; not a selection rule.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

import torch

sys.path.insert(0, os.path.dirname(__file__))
from h1_data import Corpus, Tables  # noqa: E402
from model import ARMS  # noqa: E402
from policy_index import PolicyIndex  # noqa: E402
from train_v3 import evaluate3  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--checkpoints", nargs="+", required=True, help="name=path.pt")
    ap.add_argument("--teacher", nargs="*", default=[])
    ap.add_argument("--expert", nargs="*", default=[])
    ap.add_argument("--placements", default="ml/data/placements.json")
    ap.add_argument("--device", default="mps")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    dev = torch.device(args.device)
    tables = Tables(PolicyIndex(args.placements), dev)
    corpora = [Corpus(d, dev, os.path.basename(d.rstrip("/"))) for d in args.teacher]
    corpora += [Corpus(d, dev, os.path.basename(d.rstrip("/")) + "-expert", expert=True) for d in args.expert]
    res = {}
    for spec in args.checkpoints:
        name, path = spec.split("=", 1)
        ck = torch.load(path, map_location=dev, weights_only=False)
        model = ARMS[ck.get("arm", "resnet3-b8w96")]().to(dev)
        model.load_state_dict(ck["state"])
        res[name] = {}
        for c in corpora:
            v = evaluate3(model, tables, [c], [c.indices(2)])
            res[name][c.name] = {"teacherCE": v.get("teacher"), "teacherTop1": v.get("teacher_top1"), "records": v["positions"]}
            print(f"{name} {c.name}: head-1 CE {v.get('teacher', float('nan')):.4f} top1 {v.get('teacher_top1', float('nan')):.3f} "
                  f"({v['positions']} test records)", flush=True)
    json.dump(res, open(args.out, "w"), indent=1)


if __name__ == "__main__":
    main()
