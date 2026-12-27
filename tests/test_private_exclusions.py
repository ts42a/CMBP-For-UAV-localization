"""Preserve the private pilot key check separately from public counts."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


class PrivateExclusionTests(unittest.TestCase):
    def test_controlled_reference_has_all_eligible_pilot_frames(self):
        sys.path.insert(0, str(ROOT / 'scripts/localization'))
        from frame_exclusions import load_frame_exclusions, PILOT_PREDICTIONS
        import hashlib
        path = ROOT / PILOT_PREDICTIONS
        if not path.exists():
            self.skipTest("The historical pilot keys require a controlled checkout")
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),
                         "381eeb513d3ba5ee3b014cfab869217bbc42f00087382d35147615cb45329dcc")
        keys, _ = load_frame_exclusions(PILOT_PREDICTIONS, ROOT)
        self.assertEqual(len(keys), 100)
        self.assertEqual({r for r, _ in keys}, {'01','02','03','04','05','06','08','09','10','11'})
