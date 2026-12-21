"""Exercise the benchmark report, preflight result and read-only run safeguards."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import run_study
from scripts.protocol import stage10_compare, verify
from tests.test_mac_cpu import benchmark_fixture


class WorkflowGuards(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(redirect_stderr(StringIO()))
        self.enterContext(redirect_stdout(StringIO()))

    def report(self, run, reference):
        for filename, data in [("outcomes.csv", run), ("baseline.csv", reference)]:
            with (self.base / filename).open("w", newline="") as out:
                w = csv.DictWriter(out, data[0])
                w.writeheader()
                w.writerows(data)
        (self.base / "env.json").write_text('{"system":"Darwin","model_device":"cpu"}')
        argv = ["benchmark", ".", "--reference", "baseline.csv", "--reports-dir", "."]
        with (
            patch.object(stage10_compare, "ROOT", self.base),
            patch.object(sys, "argv", argv),
        ):
            return stage10_compare.main()

    def test_cpu_report_needs_no_gpu_bundle(self):
        rows = benchmark_fixture()[0]
        self.assertEqual(self.report(rows, rows), 0)
        data = json.loads((self.base / "stage10_benchmark.json").read_text())
        self.assertTrue(data["checks"]["agreement_pass"])
        self.assertIn("CPU", (self.base / "stage10_benchmark.md").read_text())

    def test_conflicting_reference_rows_cannot_disappear(self):
        rows = benchmark_fixture()[0]
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.report(rows, [rows[0], *rows])

    def test_bad_coordinates_or_mixed_configs_cannot_score(self):
        rows = benchmark_fixture()[0]
        for invalid in ({"pred_lat": ""}, {"config_sha256": "c" * 64}):
            altered = [rows[0] | invalid, *rows[1:]]
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.report(altered, altered)

    def test_grid_requires_all_nine_draws(self):
        rows = benchmark_fixture()[0]
        broken = [rows[0] | {"offset_k": "3"}, *rows[1:]]
        self.assertEqual(self.report(broken, broken), 1)

    def test_no_joint_fixes_cannot_validate_positions(self):
        rows = benchmark_fixture()[0]
        rows[0] = rows[1] | {"offset_k": "0"}
        self.assertEqual(self.report(rows, rows), 1)

    def test_two_runs_must_use_the_same_protocol(self):
        rows = benchmark_fixture()[0]
        changed = [row | {"prereg_sha256": "d" * 64} for row in rows]
        self.assertEqual(self.report(rows, changed), 1)

    def test_same_key_must_describe_the_same_prior(self):
        rows = benchmark_fixture()[0]
        precise = [rows[0] | {"center_lat": "1.000000004"}, *rows[1:]]
        self.assertEqual(self.report(precise, rows), 0)
        self.assertEqual(self.report(rows, precise), 0)
        for field in ("center_lat", "center_lon", "offset_east_m", "offset_north_m"):
            changed = [rows[0] | {field: "3"}, *rows[1:]]
            with self.subTest(field=field):
                self.assertEqual(self.report(rows, changed), 1)
        distinct = [rows[0] | {"center_lat": "1.000000003"}, *rows[1:]]
        self.assertEqual(self.report(precise, distinct), 1)

    def test_skipped_or_empty_suite_is_not_a_pass(self):
        for summary, error in (
            ("Ran 2 tests in 0.01s\n\nOK (skipped=1)", verify.Skip),
            ("Ran 0 tests in 0.01s\n\nOK", verify.Fail),
        ):
            with self.subTest(summary=summary), self.assertRaises(error):
                verify.require_tests(summary)

    def test_zero_percent_does_not_start_default_sample(self):
        argv = ["run_study.py", "--mode", "local", "--percent", "0", "--plan-only"]
        with patch.object(sys, "argv", argv), self.assertRaises(SystemExit):
            run_study.main()

    def test_frozen_run_cannot_receive_stop_file(self):
        folder = self.base / "results/full/test"
        folder.mkdir(parents=True)
        (folder / "status.json").write_text("{}")
        argv = ["run_study.py", "--run-dir", "results/full/test", "--stop"]
        with (
            patch.object(sys, "argv", argv),
            patch.object(run_study, "ROOT", self.base),
        ):
            with self.assertRaises(SystemExit):
                run_study.main()
        self.assertFalse((folder / "STOP").exists())
