"""Synthetic tests of timing, masking, scoring and cumulative state."""

import unittest
from itertools import product
from statistics import fmean
from swiss import Exposure, US, SITES, episodes, forecast, replay, choose, gap, influence, Outcome


class ReplayTests(unittest.TestCase):
    def test_microsecond_edge(self):
        n, v = forecast(61 * US, 0.4, [(-1, 1), (0, 0), (1, 0)], 60, 0.33, 0.47)
        self.assertEqual(n, 1)
        self.assertAlmostEqual(v["update"], 0.6)

    def test_cold(self):
        _, v = forecast(0, 0.7, [], 60, 0.4, 0.3)
        self.assertEqual((v["update"], v["recent"], v["source_update"]), (0.7, 0.5, 0.4))

    def test_window(self):
        n, v = forecast(100 * US, 0.5, [(i, i == 0) for i in range(21)], 60, 0.4, 0.3)
        self.assertEqual(n, 20)
        self.assertEqual(v["update"], 1 / 22)
        self.assertEqual(v["cumulative"], 2 / 23)

    def test_boundaries(self):
        d = {t: Exposure(t, 0.4, 0) for t in [0, 600 * US, 1200 * US + 1]}
        self.assertEqual([len(x) for x in episodes(d)], [2, 1])

    def test_no_future_or_sibling(self):
        def sample(future, sibling):
            def track(a, b):
                return {0: Exposure(0, 0.6, a), 100 * US: Exposure(100 * US, 0.3, b)}

            return replay(
                {
                    ("A", 1, 0): track(0, future),
                    ("A", 1, 1): track(sibling, sibling),
                    ("B", 1, 0): track(sibling, sibling),
                },
                60,
                0.3,
                0.4,
            )

        x, y = sample(0, 0), sample(1, 1)
        for t in (0, 100 * US):
            self.assertEqual(x["A", 1, 0, t], y["A", 1, 0, t])
        self.assertNotEqual(x["A", 1, 1, 100 * US], y["A", 1, 1, 100 * US])

    def test_skips(self):
        seq = [
            Exposure(i * 100 * US, p, b)
            for i, (p, b) in enumerate([(0.2, 1), (0.4, 0), (0.6, 1), (0.1, 0), (0.9, 1)])
        ]
        self.assertEqual(list(choose(seq, "update").values()), [0, 1, 0, 1])
        self.assertEqual(list(choose(seq, "map").values()), [0, 1, 1, 0])

    def test_relabelling(self):
        streams, preds, truth = {}, {}, {}
        for site, i in product(SITES, range(9)):
            k = (site, 100, i)
            streams[k] = {}
            for t in (0, 1):
                bit = i < 2 and t == 0
                streams[k][t] = Exposure(t, 0.5, bit)
                preds[k + (t,)] = (0, dict(a=0.7 if i % 2 else 0.2, b=0.4))
                truth[k + (t,)] = Outcome(int(bit), False)
        d = influence(preds, streams, truth, "a", "b")["equal_site"]
        values = [
            fmean(
                gap(v["a"], v["b"], mask[k[2]] if truth[k].y else 0) for k, (_, v) in preds.items()
            )
            for mask in product((0, 1), repeat=2)
        ]
        self.assertAlmostEqual(min(values), d["label_bounds"][0])
        self.assertAlmostEqual(max(values), d["label_bounds"][1])


if __name__ == "__main__":
    unittest.main()
