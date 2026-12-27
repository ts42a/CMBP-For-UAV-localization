"""Offline regression tests for the supplementary sample and reported contrasts."""
import csv
import hashlib
import inspect
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

if __package__:
    from . import match, score, table
else:
    import match, score, table


class MatcherTests(unittest.TestCase):
    def test_precommitted_code(self):
        run = dict(protocol=match.PLAN, code=match.digest(match.SOURCE/"match.py"),
                   scorer=match.digest(match.SOURCE/"score.py"), initial_selection=match.FIRST)
        table.verify_files(run)
        self.assertEqual(tuple(inspect.signature(match.locate).parameters), ("q", "map_gray", "tiles"))
        with self.assertRaises(ValueError):
            table.verify_files(dict(run, initial_selection="corrupt"))

    def test_selection_order_and_exclusions(self):
        roster = [{"region_folder": g, "filename": str(i)}
                  for g in ["03", "06", "07", *match.GROUPS] for i in range(129)]
        pilots = {(g, "0") for g in match.GROUPS}
        frames, earlier = match.select(roster, pilots)
        self.assertEqual((frames, earlier), match.select(roster[::-1], pilots))
        self.assertEqual((len(frames), len(earlier)), (500, 48))
        selected = {(r["region_folder"], r["filename"]) for r in frames}
        self.assertEqual(len(selected), 500)
        self.assertFalse(selected & pilots)
        for g in match.GROUPS:
            names = list(map(str, range(1,129)))
            if g in ("01", "05", "11"):
                initial = sorted(names, key=lambda f: hashlib.sha256(
                    f"second-matcher-v1|{g}|{f}".encode()).hexdigest())[:16]
                self.assertEqual([name for name in earlier if name.startswith(g+"/")],
                                 [g+"/"+f for f in initial])
                names = [name for name in names if name not in initial]
            ranked = sorted(names, key=lambda f: hashlib.sha256(
                f"second-matcher-extension-v1|{g}|{f}".encode()).hexdigest())
            self.assertEqual([r["filename"] for r in frames if r["region_folder"] == g], ranked[:100])
        with self.assertRaises(ValueError):
            match.select(roster+[roster[-1]], pilots)
        with self.assertRaises(ValueError):
            match.select(roster[:-22], pilots)

    def test_frozen_offsets(self):
        frame = dict(region_folder="08", filename="synthetic", lat="0", lon="0")
        seed = hashlib.sha256(b"20260927|08|synthetic|300|2").digest()
        e,n = np.random.default_rng(int.from_bytes(seed[:8],"little")).normal(0.,150.,size=2)
        self.assertEqual(match.prior(frame,300,2),(n/110574., e/111320.))

    def test_synthetic_controls(self):
        match.control()

    def test_constant_and_paired_intervals(self):
        data = np.zeros((5,100,9,5))
        data[...,4] = .75
        data[...,0:2] = 1
        part = score.summary(data)["equal_regions"]
        self.assertEqual(part["joint_correct"]["dino_only"],4500)
        targets = (1.,0.,-1.,.1875,-.3125,-.5)
        for name,v in zip(score.FIELDS,targets,strict=True):
            self.assertCountEqual(part["estimates"][name].values(), [v,v,v])
        self.assertEqual(part["dino"]["photos_with_success"],500)
        self.assertEqual(part["rootsift"]["photos_with_accept"],0)

    def test_keep_photos_and_pairs_intact(self):
        data = np.zeros((5,100,9,5))
        data[:,:50,:,0:4] = 1
        data[...,4] = .5
        out = score.summary(data)
        g1 = out["01"]["estimates"]
        self.assertEqual(g1["dino_success_rate"],dict(value=.5,low95=.4,high95=.6))
        self.assertCountEqual(g1["success_delta"].values(),[0.,0.,0.])
        self.assertCountEqual(g1["rootsift_brier_reduction"].values(),[0.,0.,0.])

    def test_invalid_scores_fail(self):
        data = np.zeros((5,100,9,5))
        with self.assertRaises(ValueError):
            score.summary(data[:,:,:8])
        data[1,0,0,1] = 1
        with self.assertRaises(ValueError):
            score.summary(data)
        data[1,0,0,1] = np.nan
        with self.assertRaises(ValueError):
            score.summary(data)

    def test_join_requires_unique_keys_and_seal(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)/"synthetic.csv"
            with p.open("w",newline="") as out:
                csv.writer(out).writerows([["region","filename","radius_m","offset_k"],
                                           ["01","q",100,1],["01","q",100,1]])
            for digest,key in [(match.digest(p),("01","q",100,1)),
                               (match.digest(p),("01","orphan",100,1)), ("bad",("01","q",100,1))]:
                with self.assertRaises(ValueError):
                    score.selected_rows(p,digest,{key})


class AggregateTests(unittest.TestCase):
    def setUp(self):
        self.payload = json.loads((Path(__file__).parent/"summary.json").read_bytes())

    def test_released_report(self):
        rows = table.table()
        self.assertEqual([row[0] for row in rows[1:]], [*match.GROUPS, "All"])
        self.assertEqual(len(rows[0]),8)
        self.assertEqual(self.payload["private_sha256"]["forecast"],score.FORECAST)
        self.assertEqual(self.payload["private_sha256"]["dino"],score.DINO)

    def test_invalid_omission(self):
        self.payload["omit_region"]["05"]["reduction_delta"] += .002
        with self.assertRaises(ValueError):
            table.verify(self.payload)

    def test_invalid_photo_total(self):
        self.payload["results"]["08"]["rootsift"]["photos_with_accept"] = 101
        with self.assertRaises(ValueError):
            table.verify(self.payload)

    def test_invalid_region_total(self):
        self.payload["results"]["10"]["attempts"] -= 9
        with self.assertRaises(ValueError):
            table.verify(self.payload)


if __name__ == "__main__":
    unittest.main()
