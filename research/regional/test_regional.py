import unittest
from fractions import Fraction as F
from itertools import product
from pathlib import Path
from statistics import mean

if __package__:
    from . import audit
else:
    import audit


class Regional(unittest.TestCase):
    def test_split_by_direct_scoring(self):
        for p in product([F(0), F(1, 2), F(1)], repeat=3):
            m = mean(p)
            for y in product([F(0), F(1)], repeat=3):
                model = mean((a - b)**2 for a, b in zip(p, y))
                fixed = mean((m - b)**2 for b in y)
                delta = F(1, 4) - model
                self.assertEqual(audit.split(m, mean(y), delta),
                                 (F(1, 4) - fixed, fixed - model, delta))

    def test_nearest_tie_by_exhaustive_grid(self):
        scores = dict(a=F(-3), b=F(0), c=F(1))
        out = audit.sensitivity(scores)
        # Twelve units of mass start at (4, 4, 4).
        moves = [sum(abs(x - 4) for x in (a, b, c)) for a, b, c in product(range(13), repeat=3)
                 if a + b + c == 12 and c >= 3 * a]
        self.assertEqual(out["minimum_mass"], F(min(moves), 24))
        self.assertEqual(out["donor_share_if_others_equal"], F(1, 7))

    def test_no_tie_and_insufficient_mass(self):
        self.assertIsNone(audit.sensitivity({"a": -1, "b": -2}))
        with self.assertRaises(ValueError):
            audit.sensitivity(dict(a=-8, b=-7, c=1))

    def test_released_results_and_joint_bound(self):
        here = Path(__file__).resolve().parent
        root = here.parents[1]
        self.assertEqual(audit.render(root), (here / "results.json").read_text())
        data = audit.analyze(root)
        for m in ["dino", "rootsift"]:
            scores = {k: v[-1] for k, v in data[m]["units"].items()}
            delta = mean(scores.values())
            spread = scores["10"] - scores["01"]
            self.assertEqual(delta + data[m]["tie"]["minimum_mass"] * spread, 0)
            self.assertGreaterEqual(delta + data["minimum_joint_mass"] * spread, 0)
            self.assertLess(data["minimum_joint_mass"], F(7, 100))
            self.assertGreater(data[m]["move_07_from_01_to_10"], 0)


if __name__ == "__main__":
    unittest.main()
