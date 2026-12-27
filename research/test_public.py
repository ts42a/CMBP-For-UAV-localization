"""Failure paths for the public checker. Run with unittest from the project root."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import study


class PublicChecks(unittest.TestCase):
    def test_article_tables(self):
        rows = study.article_tables()
        self.assertEqual(len(rows), 8)
        self.assertEqual(sum(len(row) for table in rows for row in table), 387)
        self.assertEqual(rows[-1][-1][-3:], ["−0.01923", "−0.01015", "−0.02937"])

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.file = self.base / "summary"
        self.file.write_bytes(b"observation\n")
        self.digest = study.digest(self.file)

    def test_mismatch_and_absence(self):
        study.verify(self.base, self.file.name, self.digest)
        self.file.write_bytes(b"changed\n")
        for path in (self.file.name, "missing"):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "changed"):
                study.verify(self.base, path, self.digest)

    def test_nonlocal_or_redirected_entry(self):
        (self.base / "link").symlink_to(self.file)
        for path in ("../summary", "link", self.file):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "Unsafe"):
                study.verify(self.base, path, self.digest)

    def test_dropped_row_cannot_shrink_public_scope(self):
        path = self.base / "research/inputs.sha256"
        path.parent.mkdir()
        path.write_text(f"{self.digest}  summary\n")
        with (
            patch.object(study, "ROOT", self.base),
            self.assertRaisesRegex(ValueError, "inputs.sha256"),
        ):
            study.checked_public_files()

    def test_empty_or_duplicate_rows(self):
        with patch.object(study, "ROOT", self.base):
            for rows in ("", f"{self.digest}  summary\n" * 2):
                self.file.write_text(rows)
                with self.assertRaises(ValueError):
                    study.manifest(self.file.name)

    def test_restore_will_not_reuse_paths(self):
        with patch.object(study, "history") as history:
            with self.assertRaisesRegex(ValueError, "unused"):
                study.restore(self.base, self.base)
            history.assert_not_called()
        self.assertEqual(study.digest(self.file), self.digest)

    def test_counts_include_unterminated_lines(self):
        files = {"x.py": b"1\r\n2", "tests/alpha.py": b"A", "a/test_x.py": b"B"}
        self.assertEqual(study.size(files), {"files": 3, "lines": 4, "bytes": 6})
        self.assertEqual(study.size(files, False), {"files": 1, "lines": 2, "bytes": 4})

    def test_python_only_revision_omits_absent_pathspecs(self):
        with (
            patch("study.subprocess.run") as tree,
            patch("study.subprocess.check_output") as archive,
        ):
            tree.return_value.returncode = 0
            tree.return_value.stdout = b"study.py\0reports/aggregate.json\0"
            archive.side_effect = [str(self.base), OSError("stop at archive")]
            with self.assertRaisesRegex(OSError, "stop at archive"):
                study.source_snapshot(self.base, "HEAD")
            self.assertEqual(archive.call_args.args[0][4:], ["--", "*.py"])


    def test_history_must_be_separate(self):
        with self.assertRaisesRegex(ValueError, "separate"):
            study.private_root(study.ROOT)

    def test_history_requires_explicit_repo_root(self):
        with patch("study.subprocess.check_output", return_value=str(self.base.parent)):
            with self.assertRaisesRegex(ValueError, "repository root"):
                study.source_snapshot(self.base)

    def test_no_attempt_to_fetch_missing_history(self):
        with (
            patch("study.subprocess.run") as tree,
            patch("study.subprocess.check_output", return_value=str(self.base)),
        ):
            tree.return_value.returncode = 1
            with self.assertRaisesRegex(ValueError, "unavailable"):
                study.source_snapshot(self.base)
            self.assertEqual(tree.call_args.kwargs["env"]["GIT_ALLOW_PROTOCOL"], "")
            self.assertEqual(tree.call_count, 1)
