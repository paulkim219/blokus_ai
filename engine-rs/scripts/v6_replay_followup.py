"""Read out nested planning budgets, candidate discovery and observable-history controls."""

import math
import random
import statistics

ARMS = ("generic", "generic_repeat", "oracle", "history", "wrong_history")


def validate(rows, seed, homogeneous, arms=ARMS):
    if [r["hero"] for r in rows] != list(range(4)):
        raise ValueError(f"incomplete rotations for seed {seed}")
    for r in rows:
        pool, base, tail = r["pool"], r["base"], r["proposal_candidates"]
        nominees, planning = r["nominees"], r["planning"]
        if (r["seed"] != seed or pool[:len(base)] != base or len(set(pool)) != len(pool)
                or set(base) & set(tail) or len(tail) != len(set(tail))
                or set(nominees) != set(arms) or set(planning) != set(arms)
                or any((m not in tail if tail else m is not None) for m in nominees.values())
                or set(pool) != set(base) | (set(nominees.values()) - {None})):
            raise ValueError(f"invalid candidate lists for seed {seed}")
        vectors = [r["evaluation"]]
        for arm in arms:
            if len(planning[arm]) != 2:
                raise ValueError(f"missing planning budget for {arm}")
            vectors.extend(planning[arm])
        if any(len(v) != len(pool) or not all(map(math.isfinite, v)) for v in vectors):
            raise ValueError(f"invalid margins for seed {seed}")
        if len(r["posterior"]) != 4 or any(
            len(p) != 3 or any(not 0 <= x <= 1 for x in p) or not math.isclose(sum(p), 1.0)
            for p in r["posterior"]
        ):
            raise ValueError(f"invalid seat posterior for seed {seed}")
        if homogeneous and any(planning[a] != planning["generic"] or nominees[a] != nominees["generic"]
                               for a in ("oracle", "history", "wrong_history")):
            raise ValueError(f"shared-stream identity failed for seed {seed}")


def choices(row, arm, budget):
    pool, base = row["pool"], row["base"]
    scores = row["planning"][arm][budget]

    def pick(extra):
        available = set(base).union(extra)
        indices = [i for i, m in enumerate(pool) if m in available]
        return max(indices, key=scores.__getitem__, default=None)

    # Eligibility, ranking and tie order use no held-out evaluation values.
    return {"base": pick([]), "own": pick([row["nominees"][arm]]), "pool": pick(pool),
            "generic_list": pick([row["nominees"]["generic"]])}


def pairs(row, budget):
    arms = tuple(row["planning"])
    picks = {a: choices(row, a, budget) for a in arms}
    values = row["evaluation"]

    def comparison(name, a, b):
        return name, (a != b, 0.0 if a == b else values[a] - values[b])

    results = {}
    comparisons = [
        ("sampling_noise", "generic_repeat", "generic"),
        ("exact_information", "oracle", "generic"),
        ("observable_history", "history", "generic"),
        ("correct_vs_wrong_history", "history", "wrong_history"),
    ]
    if "population" in picks:
        comparisons.extend([
            ("population_vs_generic", "population", "generic"),
            ("oracle_vs_population", "oracle", "population"),
            ("history_vs_population", "history", "population"),
        ])
    if "lineup" in picks:
        comparisons.extend([
            ("oracle_vs_lineup", "oracle", "lineup"),
            ("lineup_vs_population", "lineup", "population"),
            ("lineup_vs_generic", "lineup", "generic"),
        ])
    if "family_history" in picks:
        comparisons.extend([
            ("family_history_vs_population", "family_history", "population"),
            ("oracle_vs_family_history", "oracle", "family_history"),
            ("family_history_vs_lineup", "family_history", "lineup"),
        ])
    for label, arm, control in comparisons:
        for scope in ("base", "own", "pool"):
            k, v = comparison(f"{label}_{scope}", picks[arm][scope], picks[control][scope])
            results[k] = v
    for arm in ("generic", "oracle", "history"):
        k, v = comparison(f"{arm}_nomination_vs_base", picks[arm]["own"], picks[arm]["base"])
        results[k] = v
        if arm != "generic":
            k, v = comparison(f"{arm}_own_vs_generic_nomination", picks[arm]["own"], picks[arm]["generic_list"])
            results[k] = v
    return results


def aggregate(by_seed):
    rows = [r for block in by_seed for r in block]
    seeds = [statistics.mean(delta for _, delta in block) for block in by_seed]
    gain = statistics.mean(seeds)
    changed = [delta for diff, delta in rows if diff]
    interval = None
    if len(seeds) > 1:
        rng = random.Random(611)
        draws = sorted(sum(rng.choices(seeds, k=len(seeds))) / len(seeds) for _ in range(2000))
        interval = [draws[49], draws[1949]]
    return {"mean_paired_margin_gain": gain, "seed_bootstrap_95": interval,
            "changed_decisions": len(changed), "changed_fraction": len(changed) / len(rows),
            "mean_gain_when_changed": statistics.mean(changed) if changed else None}


def summarize(blocks, low, high):
    rows = [r for block in blocks for r in block]
    arms = ARMS + tuple(a for a in ("population", "lineup", "family_history") if a in rows[0]["planning"])
    summary = {"seed_blocks": len(blocks), "scheduled_decisions": len(rows),
               "decisions_with_outside_candidates": sum(bool(r["proposal_candidates"]) for r in rows),
               "different_nominee_from_generic": {
                   a: sum(r["nominees"][a] != r["nominees"]["generic"] for r in rows) for a in arms[1:]},
               "budgets": {}}
    if "lineup" in arms:
        same = [r for r in rows if identical_opponents(r)]
        summary["lineup_identity"] = {
            "identical_opponent_decisions": len(same),
            "exact_matches_with_oracle": sum(lineup_matches_oracle(r) for r in same),
            "differs_from_oracle_elsewhere": sum(not lineup_matches_oracle(r) for r in rows
                                                 if not identical_opponents(r))}
    effects = []
    for index, budget in enumerate((low, high)):
        data = [[pairs(r, index) for r in block] for block in blocks]
        by_metric = {key: [[x[key] for x in block] for block in data] for key in data[0][0]}
        effects.append(by_metric["exact_information_base"])
        summary["budgets"][str(budget)] = {key: aggregate(values) for key, values in by_metric.items()}
    nested = [[(False, hi[1] - lo[1]) for lo, hi in zip(a, b)] for a, b in zip(*effects)]
    interaction = aggregate(nested)
    summary["extra_exact_information_gain_high_minus_low_base"] = {
        k: interaction[k] for k in ("mean_paired_margin_gain", "seed_bootstrap_95")}
    return summary


TRANSFER_POLICIES = {"l7-imitation", "next-seat-response", "edge-preservation"}


def identical_opponents(row):
    return len({p for s, p in enumerate(row["policies"]) if s != row["hero"]}) == 1


def lineup_matches_oracle(row):
    return (row["planning"]["lineup"] == row["planning"]["oracle"]
            and row["nominees"]["lineup"] == row["nominees"]["oracle"])


def validate_lineup(rows, seed, homogeneous):
    validate_transfer(rows, seed, homogeneous, ARMS + ("population", "lineup"))
    # With one policy at all three opponent seats every permutation is the actual lineup.
    for row in rows:
        if identical_opponents(row) and not lineup_matches_oracle(row):
            raise ValueError(f"lineup/oracle identity failed for seed {seed}, hero {row['hero']}")


def validate_family(rows, seed, homogeneous):
    validate_transfer(rows, seed, homogeneous, ARMS + ("population", "lineup", "family_history"))
    for row in rows:
        for p in row["family_posterior"]:
            if len(p) != 3 or any(not 0 <= x <= 1 for x in p) or not math.isclose(sum(p), 1.0):
                raise ValueError(f"invalid family posterior for seed {seed}")
        if not math.isfinite(row["family_log_likelihood_gain_sum"]):
            raise ValueError(f"invalid family prediction gain for seed {seed}")
    for row in rows:
        if identical_opponents(row) and not lineup_matches_oracle(row):
            raise ValueError(f"lineup/oracle identity failed for seed {seed}, hero {row['hero']}")


def validate_population(rows, seed, homogeneous):
    validate_transfer(rows, seed, homogeneous, ARMS + ("population",))


def validate_transfer(rows, seed, homogeneous, arms=ARMS):
    validate(rows, seed, homogeneous, arms)
    for row in rows:
        hero = row["hero"]
        policies = row["policies"]
        if (len(policies) != 4 or policies[hero] != "population-prior"
                or any(p not in TRANSFER_POLICIES for s, p in enumerate(policies) if s != hero)
                or not math.isfinite(row["history_log_likelihood_gain_sum"])
                or not 0 <= row["observed_actions_after_warmup"] <= len(row["prefix"])):
            raise ValueError(f"invalid held-out transfer evidence for seed {seed}")


def transfer_readout(blocks, result, high, primary="observable_history_own"):
    rows = [r for block in blocks for r in block]
    actions = sum(r["observed_actions_after_warmup"] for r in rows)
    gain = sum(r["history_log_likelihood_gain_sum"] for r in rows)
    extra = {}
    if "family_log_likelihood_gain_sum" in rows[0]:
        fa = sum(r["family_observed_actions_after_warmup"] for r in rows)
        extra["family_prediction_gain_nats_per_action"] = (
            sum(r["family_log_likelihood_gain_sum"] for r in rows) / fa if fa else None)
        extra["family_scored_prefix_actions"] = fa
    return {**extra, "primary_comparison": primary,
            "primary_planning_samples": high,
            "primary": result["budgets"][str(high)][primary],
            "scored_prefix_actions": actions,
            "history_prediction_gain_nats_per_action": gain / actions if actions else None}
