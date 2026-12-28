"""Synthetic invariants and a queue-free cross-check of the policy replay."""

from __future__ import annotations

import math
import random
import unittest
from collections import Counter, defaultdict
from fractions import Fraction

import decision as d


def pairs(*times):
    return [((t, 2 * i), (u, 2 * i + 1)) for i, (t, u) in enumerate(times)]


def brute_force(stream, policy, lag, p, feedback):
    """Independent selection by scanning previous attempted slots at every step."""
    called = []
    result = []
    for first, second in stream:
        available = [k for t, k in called if first[0] - t > 1 + lag][-20:]
        if policy == "map":
            available = []
        bits = sum(feedback[k] for k in available)
        prior = Fraction(1, 2) if policy == "history" else Fraction(p[first[1]])
        probability = (2 * prior + bits) / (2 + len(available))
        take_first = probability >= Fraction(1, 2)
        result.append((take_first, probability == Fraction(1, 2), len(available)))
        called.append(first if take_first else second)
    return result


class Clocks(unittest.TestCase):
    def test_episode_boundaries_and_tie_order(self):
        frames = [
            d.Photo("01", "b", 2, 5000),
            d.Photo("01", "a", 3, 5000),
            d.Photo("01", "e", 4, 6201),
            d.Photo("01", "c", 1, 5600),
            d.Photo("02", "x", 5, 6202),
            d.Photo("06", "y", 92, 6203),
            d.Photo("06", "z", 185, 6204),
        ]
        self.assertEqual(
            [[p.filename for p in s] for s in d.episodes(frames)],
            [["a", "b", "c"], ["e"], ["x"], ["y"], ["z"]],
        )

    def test_exact_release_forecast_boundary(self):
        stream = pairs((0, 1), (61, 61), (62, 62))
        self.assertEqual(
            d.select(stream, "history", 60, {}, {0: 0}),
            [(True, True, 0), (True, True, 0), (False, False, 1)],
        )

    def test_no_self_tied_or_sibling_feedback(self):
        stream = pairs((0, 0), (0, 0), (1, 1), (2, 2))
        actual = d.select(stream, "history", 0, {}, {0: 0, 2: 1})
        self.assertEqual(actual, [(True, True, 0)] * 3 + [(True, True, 2)])
        other_stream = pairs((0, 0), (2, 2))
        self.assertEqual(
            d.select(other_stream, "history", 0, {}, {0: 0}), [(True, True, 0), (False, False, 1)]
        )

    def test_unconditional_second_slot_and_masked_feedback(self):
        stream = pairs((0, 30), (36, 37), (38, 39))
        # Only the second result can have arrived before the third decision.
        p = {0: 0.3, 2: 0.3, 4: 0.3}
        result = d.select(stream, "update", 5, p, {1: 1})
        self.assertEqual(result, [(False, False, 0), (False, False, 0), (True, False, 1)])
        self.assertEqual(result, d.select(stream, "update", 5, p, {0: 0, 1: 1, 2: 1}))
        self.assertEqual(d.select(stream, "map", 5, p, {}), [(False, False, 0)] * 3)

    def test_exact_ties_and_just_below(self):
        stream = pairs((0, 1), (10, 11))
        for p, expected in [(0.75, (True, True, 1)), (math.nextafter(0.75, 0), (False, False, 1))]:
            self.assertEqual(
                d.select(stream, "update", 5, {0: 0.5, 2: p}, {0: 0}), [(True, True, 0), expected]
            )

    def test_future_perturbation(self):
        stream = pairs((0, 1), (10, 11), (20, 21))
        original = d.select(stream, "history", 5, {}, {0: 0, 3: 1})
        changed = d.select(stream, "history", 5, {}, {0: 0, 3: 0})
        self.assertEqual(original[:2], changed[:2])
        self.assertNotEqual(original[-1], changed[-1])

    def test_last_twenty_and_tied_returns(self):
        rng = random.Random(20261227)
        stream = sorted(rng.choices(range(300), k=240))
        stream = pairs(*zip(stream[::2], stream[1::2]))
        forecasts = {j: rng.choice([0.25, 0.5, 0.75, rng.random()]) for j in range(240)}
        feedback = {j: rng.randrange(2) for j in range(240)}
        for name in d.SELECTORS:
            for lag in (0, 5, 60):
                actual = d.select(stream, name, lag, forecasts, feedback)
                self.assertEqual(actual, brute_force(stream, name, lag, forecasts, feedback))
                self.assertEqual(max(c.window for c in actual), 0 if name == "map" else 20)

    def test_hash_rotation_permutations_and_sibling_isolation(self):
        a = d.Photo("01", "synthetic", 1, 0)
        b = d.Photo("01", "later", 2, 20)
        for mixed in (False, True):
            keys = [d.slot(a, i, mixed)[1] for i in range(9)]
            self.assertCountEqual([k[2:] for k in keys], d.SCENARIOS)
            self.assertEqual(keys[0][2:], (300, 2) if mixed else (100, 0))
            stream = [
                (
                    d.slot(p, 0, mixed),
                    d.slot(
                        p._replace(second=p.second + 1, filename=p.filename + "-skip"), 0, mixed
                    ),
                )
                for p in (a, b)
            ]
            bits = dict.fromkeys(keys, 1)
            bits[keys[0]] = 0
            self.assertEqual(
                d.select(stream, "history", 5, {}, bits), [(True, True, 0), (False, False, 1)]
            )

    def test_drop_terminal_singletons_before_scoring(self):
        segments = [
            [d.Photo(region, f"synthetic{j}", j, j) for j in range(3)]
            for region in ("01", "03", "05", "06", "10", "08", "11")
        ]
        p = {d.slot(photo, i, False)[1]: 0.5 for s in segments for photo in s for i in range(9)}
        truth = {k: d.Outcome(0, None, 100) for k in p if k[1] != "synthetic2"}
        for mixed in (False, True):
            summary = d.replay(segments, mixed, 5, p, {}, truth)
            self.assertEqual(summary["pooled"]["policies"]["update"]["cold_pairs"], 63)
            self.assertFalse(summary["conditions"]["update"]["passes"])


class Accounting(unittest.TestCase):
    def test_distance_boundaries_spoil_rescue_and_rejection(self):
        rescue = d.Outcome(1, 100, 100.001)
        spoil = d.Outcome(1, 100.001, 100)
        reject = d.Outcome(0, None, 100)
        self.assertEqual(d.score(rescue, spoil, True), (1, 1, 2, 1, 1, 1, 0, 1, 0))
        self.assertEqual(d.score(rescue, spoil, False), (1, 1, 0, 1, 0, 1, 1, 0, 1))
        self.assertEqual(d.score(reject, spoil, True), (1, 2, 2, 1, 1, 0, 0, 0, 0))
        self.assertEqual(d.score(reject, spoil, None), (1, 2, 2, 0, 0, 0, 0, 0, 0))
        self.assertEqual(d.score(d.Outcome(1, 300, 200), reject, True).spoils, 0)

    def test_matched_two_slot_delta_and_exact_random(self):
        totals, matched = defaultdict(Counter), defaultdict(Counter)
        choices = {p: d.Choice(p != "map", False, 1) for p in d.SELECTORS}
        d.accumulate(totals, matched, choices, d.Outcome(1, 100, 101), d.Outcome(1, 101, 100))
        summary = d.summarize(totals, matched)
        self.assertEqual(summary["matched_pairs"]["update_vs_map"]["final_two_more"], 1)
        self.assertEqual(summary["policies"]["random"]["wrong_rate"], Fraction(1, 2))
        self.assertEqual(summary["policies"]["random"]["final_rate"], Fraction(1, 2))
        self.assertIsNone(summary["policies"]["retain"]["wrong_rate"])

    def test_strict_improvement_weak_wrong_condition(self):
        one = {"final_rate": Fraction(1, 3), "wrong_rate": Fraction(1, 7)}
        test = dict(update=one.copy(), map=one, random=one)
        self.assertFalse(d.compare(test, "update")["passes"])
        test["update"]["final_rate"] += Fraction(1, 10**20)
        self.assertTrue(d.compare(test, "update")["passes"])
        test["update"]["wrong_rate"] += Fraction(1, 10**20)
        self.assertFalse(d.compare(test, "update")["passes"])

    def test_incomplete_or_invalid_inputs_stop(self):
        for value in ("nan", "inf", "-1"):
            with self.assertRaises(ValueError):
                d.distance(value)
        with self.assertRaises(ValueError):
            d.outcomes([], {}, {"required": 0})
        with self.assertRaises(ValueError):
            d.bit("2")


if __name__ == "__main__":
    unittest.main()
