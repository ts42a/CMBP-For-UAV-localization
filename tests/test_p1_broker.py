"""All handoff tests use synthetic samples or protocol constants."""

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import queue
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import numpy as np

from scripts.p0_next import blind
from scripts.p1 import isolate, broker, inference, prepare, score
from scripts.predictor.map_features import TEX, tile_texture


class IsolatedContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rgb = np.random.default_rng(47).integers(
            256, size=(1536, 2048, 3), dtype="u1"
        )
        cls.g = dict(
            height=1536, width=2048, west=6.0, north=46.0, sx=0.000002, sy=0.000002
        )
        cls.idx = blind.map_index(cls.g, cls.rgb)
        rows = [
            tile_texture(cls.rgb[t.row0 : t.row1, t.col0 : t.col1])
            for t in cls.idx.tiles
        ]
        cls.table = np.array([[r[k] for k in TEX] for r in rows])

    def test_cached_reduction_identical_even_for_empty_windows(self):
        for radius in (100, 300, 1000):
            for lat in (45.9985, 45.99995, 45.0):
                p = blind.Prior(lat, 6.0012, radius)
                a = inference.texture_features(self.idx, self.table, p)
                self.assertEqual(a, blind.features(self.idx, p))
                self.assertEqual(set(a), set(blind.COLUMNS["texture"]))

    def test_reordered_texture_disagreement_stops(self):
        with self.assertRaisesRegex(ValueError, "Disagreement"):
            inference.request(
                b"[45.99995,6.00001,100]",
                None,
                "predict",
                self.idx,
                self.table[::-1],
                None,
                crosscheck=True,
            )

    def test_worker_gets_only_prior_and_array_no_identifiers(self):
        with (
            tempfile.TemporaryDirectory() as d,
            patch.object(broker, "PRIVATE", Path(d)),
        ):
            path = Path(d) / "samples"
            path.mkdir()
            raw = bytes(range(24))
            (path / "secret.rgb").write_bytes(raw)
            row = dict(
                photo="secret",
                attempt="token",
                radius="300",
                latitude="45.9999",
                longitude="6.0021",
                draw=2,
                truth="excluded",
            )
            photo = dict(
                height=2, width=4, pixels_sha256=score.digest(raw), longitude="excluded"
            )
            for role, fields in [("predict", score.FORECAST), ("match", score.FIX)]:
                response = {k: 0 for k in fields if k != "attempt"}
                stub = SimpleNamespace(
                    stdin=io.BytesIO(), stdout=io.BytesIO(json.dumps(response).encode())
                )
                output = broker.send(stub, role, row, photo)
                self.assertEqual(output["attempt"], "token")
                data = stub.stdin.getvalue()
                a, b = data.split(b"\n", 1)
                self.assertEqual(
                    json.loads(a),
                    [45.9999, 6.0021, 300] + ([2, 4] if role == "match" else []),
                )
                self.assertEqual(b, raw if role == "match" else b"")
            with self.assertRaisesRegex(ValueError, "pixels"):
                broker.send(stub, "match", row, dict(photo, pixels_sha256="wrong"))

    def test_map_role_cannot_read_prior_sources(self):
        for role in isolate.ROLES:
            rule = isolate.profile(role, "yverdon", Path("/private/tmp/mock"))
            for part in [
                "p0_next/custody",
                "datasets/raw",
                "p1/run",
                "p1/evaluation",
                "p0_next/maps/vufflens",
            ]:
                self.assertNotIn(part, rule)
            self.assertIn("(deny network*)", rule)
            if role in ("match", "embeddings"):
                self.assertNotIn("frozen_model.json", rule)
            if role == "predict":
                self.assertNotIn("embedding.npy", rule)
        with self.assertRaises(ValueError):
            isolate.profile("match", "../custody", Path("/tmp"))

    def test_worker_rejects_identity_and_extra_prior(self):
        for line in [
            b'[45.99,6.01,300,"secret"]',
            b"[45.99,6.01,300,46,7,100]",
            b"[46,6,999]",
        ]:
            with self.assertRaises(ValueError):
                inference.request(line, None, "predict", self.idx, self.table, None)
        with self.assertRaisesRegex(ValueError, "Incomplete query"):
            inference.request(
                b"[46.0,6.0,300,2,4]",
                io.BytesIO(bytes(23)),
                "match",
                self.idx,
                None,
                (),
            )

    def test_bad_static_inputs(self):
        for table in [self.table[:-1], self.table.astype("f"), self.table + np.nan]:
            with self.assertRaises(ValueError):
                inference.resources_for("predict", self.idx, table)
        with self.assertRaises(ValueError):
            inference.resources_for("match", self.idx, np.zeros((6, 384), "f"))

    def test_receipt_must_precede_fixes(self):
        with tempfile.TemporaryDirectory() as d, patch.object(broker, "RUN", Path(d)):
            a = [dict(attempt=str(i)) for i in range(9)]
            photos = {"a": {}}

            def write(rows):
                path = Path(d) / "forecasts.jsonl"
                path.write_text(
                    "".join(
                        json.dumps(
                            dict(r, baseline=0.5, texture=0.17, n_window_tiles=22)
                        )
                        + "\n"
                        for r in rows
                    )
                )
                key = isolate.sha(path)
                receipt = dict(
                    sha256=key,
                    p0_lock_sha256=isolate.TRUST,
                    input_sha256="f",
                    count=len(a),
                    completed_utc=prepare.utc(),
                )
                (Path(d) / "forecasts.json").write_text(json.dumps(receipt))
                return key

            key = write(a)
            self.assertEqual(
                broker.read_predictions(key, photos, a, "f")["sha256"], key
            )
            for bad in [a[:-1], a[:-1] + a[:1], a + [a[1]]]:
                with self.assertRaises(ValueError):
                    broker.read_predictions(write(bad), photos, a, "f")
            with self.assertRaises(ValueError):
                broker.read_predictions(key, photos, a, "f")

    def test_prevent_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "test.json"
            broker.write_new(path, {"old": 1})
            with self.assertRaises(FileExistsError):
                broker.write_new(path, {"replacement": 2})
            self.assertEqual(json.loads(path.read_text()), {"old": 1})


class PhaseTests(unittest.TestCase):
    """Exercise the broker's real queues, receipts and failure handling without study data."""

    def setUp(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.run_dir = home / "run"
        self.enterContext(redirect_stdout(io.StringIO()))
        photos = {s: {"site": s} for s in broker.SITES}
        attempts = [dict(attempt=f"{s}-{i}", photo=s) for s in photos for i in range(9)]
        info = {}
        for site in photos:
            path = home / f"{site}.npy"
            path.write_bytes(b"map")
            info[site] = dict(map_sha256=broker.sha(path))
        broker.write_new(home / "receipt.json", dict(sites=info))
        self.enterContext(
            patch.multiple(
                broker,
                RUN=self.run_dir,
                MAPS=home,
                STATIC=home,
                preflight=lambda digest: "2020-01-01T00:00:00Z",
                verified_roster=lambda: (photos, attempts, "pinned"),
                worker=self.simulate,
            )
        )

    @staticmethod
    def simulate(role, site, work, photos, record, stop):
        while not stop.is_set():
            try:
                row = work.get_nowait()
            except queue.Empty:
                return
            if role == "predict":
                record(
                    dict(
                        attempt=row["attempt"],
                        baseline=0.5,
                        texture=0.4,
                        n_window_tiles=0,
                    )
                )
            else:
                record(
                    dict(
                        attempt=row["attempt"],
                        geo_verify_status="empty_window",
                        used_homography=0,
                        fine_inliers=0,
                        pred_lat="",
                        pred_lon="",
                        n_candidates=0,
                        n_window_tiles=0,
                    )
                )

    def predict(self):
        broker.run("predict", "pinned", None)
        return broker.sha(self.run_dir / "forecasts.jsonl")

    def test_must_present_original_digest_and_cannot_repeat(self):
        f = self.predict()
        with self.assertRaisesRegex(ValueError, "receipt mismatch"):
            broker.run("match", "pinned", "wrong")
        self.assertFalse((self.run_dir / "fixes.start.json").exists())
        broker.run("match", "pinned", f)
        receipt = json.loads((self.run_dir / "fixes.json").read_text())
        self.assertEqual(receipt["count"], 18)
        self.assertEqual(receipt["forecasts_sha256"], f)
        for role, digest in (("predict", None), ("match", f)):
            with self.assertRaises(FileExistsError):
                broker.run(role, "pinned", digest)

    def test_worker_failure_closes_both_sites(self):
        f = self.predict()
        with patch.object(broker, "worker", side_effect=OSError("failed")):
            with self.assertRaises(OSError):
                broker.run("match", "pinned", f)
        self.assertTrue((self.run_dir / "FAILED.json").exists())
        self.assertFalse((self.run_dir / "fixes.json").exists())
        with self.assertRaisesRegex(ValueError, "Closed"):
            broker.run("match", "pinned", f)

    def test_refuse_out_of_order_start_or_damaged_map(self):
        f = self.predict()
        stamp = self.run_dir / "forecasts.start.json"
        original = stamp.read_bytes()
        stamp.write_text(
            json.dumps(dict(json.loads(original), started_utc="2019-01-01T00:00:00Z"))
        )
        with self.assertRaisesRegex(ValueError, "phase order"):
            broker.run("match", "pinned", f)
        stamp.write_bytes(original)
        (broker.MAPS / "vufflens.npy").write_bytes(b"new map")
        with self.assertRaisesRegex(ValueError, "Changed search map"):
            broker.run("match", "pinned", f)
        self.assertFalse((self.run_dir / "fixes.start.json").exists())
