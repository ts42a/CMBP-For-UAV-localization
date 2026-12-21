"""Exercise reserve-survey checks without network or georeferenced imagery."""

import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from scripts.p0_next import survey


def event(i, second):
    return (
        f"{i} {second} [2300] -1,N 2,E 3,V 36,Lat 20,Lon 30,Ellh 1,2,3 50,Q\n".encode()
    )


class SurveyTests(unittest.TestCase):
    def test_rinex_epoch_coverage(self):
        head = b"RINEX VERSION / TYPE\n GPS TIME OF FIRST OBS\nEND OF HEADER\n"
        t0 = b"> 1980 01 06 00 00 10.0 0 12\n"
        t1 = b"> 1980 01 06 00 00 10.2 0 12\n"
        self.assertEqual(survey.check_epochs(head + t0 + t1, {1: (10.1,)}), 2)
        for body in (t0, t1 + t0, t0 + t1.replace(b"10.2", b"10.4")):
            with self.assertRaises(ValueError):
                survey.check_epochs(head + body, {1: (10.1,)})

    def test_mixed_control_delimiter(self):
        header = "Name;Easting;Northing;Elevation"
        row = "point,1,2,3"
        self.assertEqual(
            survey.controls_for_year([header, row], "2025")[0]["Northing"], "2"
        )
        for body in ([row, row], ["point,1,2"], ["point,1,nan,2"], ["point;1;2;3"]):
            with self.assertRaises(ValueError):
                survey.controls_for_year([header, *body], "2025")

    def test_duplicate_or_backwards_event(self):
        first = event(1, 12)
        self.assertEqual(survey.parse_events(first)[1][1:], (36, 20, 30, "50,Q"))
        for nxt in (event(1, 13), event(2, 11), event(2, 12)):
            with self.assertRaises(ValueError):
                survey.parse_events(first + nxt)

    def test_misaligned_workbook(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as book:
            book.writestr("xl/sharedStrings.xml", "<sst><si><t>Station</t></si></sst>")
            book.writestr(
                "xl/worksheets/sheet1.xml",
                """
                <worksheet><sheetData>
                <row><c r="A1" t="s"><v>0</v></c></row>
                <row><c r="A2"><v>S</v></c></row>
                <row><c r="H3"><v>1.2</v></c><c r="I3"><v>4</v></c><c r="J3"><v>3</v></c></row>
                </sheetData></worksheet>""",
            )
        output = survey.workbook(buf.getvalue())
        self.assertEqual(output["labels"], output["coordinates"])
        self.assertFalse(output["aligned"])

    def test_zip64_window_and_integrity(self):
        base = 2**32 + 136
        with survey.Window(b"abc", base) as window:
            self.assertEqual(window.seek(base + 1), base + 1)
            self.assertEqual(window.read(1), b"b")
            self.assertEqual(window.seek(-1, 2), base + 2)
            self.assertEqual(window.read(), b"c")
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.object(survey, "ROOT", Path(temp)),
        ):
            path = Path(temp) / "slice"
            path.write_bytes(b"abc")
            pin = survey.digest(b"abc")
            self.assertEqual(
                survey.read_file("slice", "", False, (40, 42, 70), pin), b"abc"
            )
            path.write_bytes(b"abd")
            with self.assertRaises(ValueError):
                survey.read_file("slice", "", False, (40, 42, 70), pin)
            with self.assertRaises(ValueError):
                survey.read_file("slice", "", False, (40, 44, 70))
