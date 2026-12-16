"""Recompute the two archived screens and compare the original five arms exactly."""
from pathlib import Path
import gzip
import json
import math
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "engine-rs/scripts"))
import v6_replay_followup as replay


def load(name, validate):
    folder = HERE / name
    protocol = json.loads((folder / "manifest.json").read_text())
    summary = json.loads((folder / "summary.json").read_text())
    with gzip.open(folder / "blocks.jsonl.gz", "rt") as f:
        blocks = [json.loads(line) for line in f]
    assert len(blocks) == protocol["seeds"] == 128
    assert protocol["planning"] == 128 and protocol["evaluation"] == 64
    for seed, rows in enumerate(blocks, 148_000_000):
        validate(rows, seed, False)
    result = replay.summarize(blocks, protocol["low_planning"], protocol["planning"])
    result.update(replay.transfer_readout(blocks, result, 128, protocol["primary"]))
    assert result == summary
    return blocks


def main():
    frozen = load("frozen", replay.validate_transfer)
    population = load("population", replay.validate_population)
    extra = 0
    interaction = []
    for original, extended in zip(frozen, population):
        by_seed = []
        for old, new in zip(original, extended):
            n = len(old["pool"])
            extra += int(len(new["pool"]) > n)
            for key in old.keys() - {"pool", "evaluation", "nominees", "planning"}:
                assert old[key] == new[key]
            for key in ("pool", "evaluation"):
                assert old[key] == new[key][:n]
            for arm in replay.ARMS:
                assert old["nominees"][arm] == new["nominees"][arm]
                for budget in (0, 1):
                    assert old["planning"][arm][budget] == new["planning"][arm][budget][:n]
            diffs = []
            for budget in (0, 1):
                comp = replay.pairs(new, budget)
                for scope in ("base", "own", "pool"):
                    total = comp[f"exact_information_{scope}"][1]
                    prior = comp[f"population_vs_generic_{scope}"][1]
                    residual = comp[f"oracle_vs_population_{scope}"][1]
                    assert math.isclose(total, prior + residual, abs_tol=1e-12)
                diffs.append(comp["oracle_vs_population_own"][1])
            by_seed.append((False, diffs[1] - diffs[0]))
        interaction.append(by_seed)
    effect = replay.aggregate(interaction)
    print("Verified both summaries and all original candidates on 512 decisions.")
    print("New nominees outside the old pool", extra)
    print("Oracle vs population, 128 minus 32 draws",
          effect["mean_paired_margin_gain"], effect["seed_bootstrap_95"])


if __name__ == "__main__":
    main()
