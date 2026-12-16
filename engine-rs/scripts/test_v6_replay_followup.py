"""Regression checks for the replay's discovery and held-out scoring contrasts."""
import unittest

from v6_replay_followup import ARMS, pairs


class DiscoveryContrasts(unittest.TestCase):
    def test_same_selector_can_benefit_from_different_nomination(self):
        # Generic and oracle agree on every ranking. Only oracle can nominate 30.
        row = {"base": [10], "pool": [10, 20, 30],
               "nominees": {a: 30 if a == "oracle" else 20 for a in ARMS},
               "planning": {a: [[0, 1, 2], [0, 1, 2]] for a in ARMS},
               "evaluation": [5, 3, 9]}
        for budget in (0, 1):
            results = pairs(row, budget)
            self.assertEqual(results["exact_information_base"], (False, 0))
            self.assertEqual(results["exact_information_pool"], (False, 0))
            self.assertEqual(results["exact_information_own"], (True, 6))
            self.assertEqual(results["oracle_own_vs_generic_nomination"], (True, 6))
            # Planning still chooses 20 over 10 despite its worse independent score.
            self.assertEqual(results["generic_nomination_vs_base"], (True, -2))

    def test_population_split_uses_each_arms_own_nominee(self):
        arms = ARMS + ("population",)
        row = {"base": [10], "pool": [10, 20, 30],
               "nominees": {a: {"population": 30, "oracle": 20}.get(a, 20) for a in arms},
               "planning": {a: [[2, 1, 3], [2, 1, 3]] for a in arms},
               "evaluation": [1, 6, 3]}
        row["planning"]["oracle"] = [[0, 2, 1], [0, 2, 1]]
        for budget in (0, 1):
            results = pairs(row, budget)
            self.assertEqual(results["population_vs_generic_own"], (True, 2))
            self.assertEqual(results["oracle_vs_population_own"], (True, 3))
            self.assertEqual(results["history_vs_population_own"], (True, -2))
            for scope in ("base", "own", "pool"):
                self.assertEqual(results[f"exact_information_{scope}"][1],
                                 results[f"population_vs_generic_{scope}"][1]
                                 + results[f"oracle_vs_population_{scope}"][1])

    def test_lineup_contrasts_add_up(self):
        arms = ARMS + ("population", "lineup")
        row = {"base": [10], "pool": [10, 20, 30],
               "nominees": {a: 20 for a in arms},
               "planning": {a: [[2, 1, 0], [2, 1, 0]] for a in arms},
               "evaluation": [1, 6, 3]}
        row["planning"]["oracle"] = [[0, 2, 1], [0, 2, 1]]
        row["planning"]["lineup"] = [[0, 1, 2], [0, 1, 2]]
        row["nominees"]["lineup"] = 30
        for budget in (0, 1):
            r = pairs(row, budget)
            self.assertEqual(r["oracle_vs_lineup_own"], (True, 3))
            self.assertEqual(r["lineup_vs_population_own"], (True, 2))
            for scope in ("base", "own", "pool"):
                self.assertEqual(r[f"oracle_vs_population_{scope}"][1],
                                 r[f"oracle_vs_lineup_{scope}"][1] + r[f"lineup_vs_population_{scope}"][1])

    def test_family_contrasts_add_up(self):
        arms = ARMS + ("population", "lineup", "family_history")
        row = {"base": [10], "pool": [10, 20, 30], "nominees": {a: 20 for a in arms},
               "planning": {a: [[2, 1, 0], [2, 1, 0]] for a in arms}, "evaluation": [1, 6, 3]}
        row["planning"]["oracle"] = [[0, 2, 1], [0, 2, 1]]
        row["planning"]["family_history"] = [[0, 1, 2], [0, 1, 2]]
        row["nominees"]["family_history"] = 30
        for budget in (0, 1):
            r = pairs(row, budget)
            for scope in ("base", "own", "pool"):
                self.assertEqual(r[f"oracle_vs_population_{scope}"][1],
                                 r[f"oracle_vs_family_history_{scope}"][1] + r[f"family_history_vs_population_{scope}"][1])

    def test_lineup_identity_gate(self):
        from v6_replay_followup import identical_opponents, lineup_matches_oracle
        row = {"hero": 1, "policies": ["l7-imitation", "population-prior", "l7-imitation", "l7-imitation"],
               "planning": {"lineup": [[1.0], [2.0]], "oracle": [[1.0], [2.0]]},
               "nominees": {"lineup": None, "oracle": None}}
        self.assertTrue(identical_opponents(row) and lineup_matches_oracle(row))
        row["planning"]["lineup"] = [[1.0], [2.5]]
        self.assertFalse(lineup_matches_oracle(row))
        row["policies"][0] = "edge-preservation"
        self.assertFalse(identical_opponents(row))

    def test_unavailable_decision_stays_in_denominator(self):
        row = {"base": [], "pool": [], "nominees": dict.fromkeys(ARMS),
               "planning": {a: [[], []] for a in ARMS}, "evaluation": []}
        self.assertTrue(all(pair == (False, 0) for pair in pairs(row, 0).values()))
        row["nominees"]["population"] = None
        row["planning"]["population"] = [[], []]
        self.assertEqual(pairs(row, 1)["oracle_vs_population_own"], (False, 0))


if __name__ == "__main__":
    unittest.main()
