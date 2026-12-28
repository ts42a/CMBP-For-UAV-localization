"""Synthetic clock, masking, geometry and algebra tests. No research records needed."""

import unittest
import replay as r
import numpy as np
import pandas as pd


class Timing(unittest.TestCase):
    def test_strict_and_ties(self):
        t = np.array([0, 0, 61, 62, 123, 124])
        stop, _ = r.windows(t, np.ones(6), 60, np.zeros(6))
        np.testing.assert_array_equal(stop, [0, 0, 0, 2, 3, 4])
        stop, _ = r.windows(np.arange(4), np.ones(4), 0, np.zeros(4))
        np.testing.assert_array_equal(stop, [0, 0, 1, 2])

    def test_serial_backlog(self):
        ts = np.array([0, 1, 6, 7, 11, 12])
        stops, _ = r.windows(ts, np.ones(len(ts)), "queue", np.full(len(ts), 5))
        np.testing.assert_array_equal(stops, [0, 0, 0, 1, 1, 2])

    def test_eviction_and_current(self):
        t = np.array([0, 0, 0, 62, 63])
        a = np.array([0, 0, 1, 0, 1])

        def f():
            return r.history(t, a, t, [np.arange(len(t))], 60, [2])

        n, c, last, s = f()
        self.assertEqual(s[2][3], 1)
        self.assertEqual(last[3], 1)
        a[3:] = 1 - a[3:]
        np.testing.assert_array_equal(f()[-1][2], s[2])
        self.assertEqual(r.forecasts(0.17, 0, 0), {"update": 0.17, "recent": 0.5})

    def test_boundary(self):
        x = pd.DataFrame(
            dict(
                region=["05", "06", "06", "06", "06"],
                side=[0, 0, 1, 1, 1],
                t=[0, 1, 2, 602, 1203],
                filename=list("abcde"),
            )
        )
        x = x.loc[x.index.repeat(9)].copy()
        x["radius_m"] = np.tile(np.repeat(r.RADII, 3), 5)
        x["offset_k"] = np.tile(np.arange(3), 15)
        e, rot = r.groups_for_photos(x)
        np.testing.assert_array_equal(e, [1, 2, 3, 3, 4])
        self.assertTrue((rot < 9).all())

    def test_perturbations(self):
        episodes = np.repeat([1, 2], 7)
        t = np.tile(np.repeat(np.arange(7) * 31, 9), 2)
        for mixed in [False, True]:
            seq = list(r.stream_indices(episodes, np.arange(14) % 9, mixed))
            np.testing.assert_array_equal(np.sort(np.concatenate(seq)), np.arange(len(t)))

            def hist():
                return r.history(t, a, t, seq, 60, [20])[-1][20]

            for row in range(len(t)):
                a = np.zeros(len(t))
                a[row] = 1
                idx = next(s for s in seq if row in s)
                changed = idx[t[idx] > t[row] + 61]
                np.testing.assert_array_equal(np.flatnonzero(hist()), changed)

    def test_accounting(self):
        g = np.repeat(r.GROUPS, 2)
        a = np.ones(14)
        p = np.zeros(14)
        u = np.ones(14)
        y = a.copy()
        y[1:3] = 0
        val = r.attribution(g, a, y, p, u)
        self.assertAlmostEqual(val["true_gain"], 10 / 14)
        self.assertAlmostEqual(val["bounds"][0], -1)
        self.assertEqual(val["wrong_to_erase"], 7)


if __name__ == "__main__":
    unittest.main()
