import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import analyze_visual_rhythm as rhythm


class RhythmTests(unittest.TestCase):
    def test_bottom_activity_is_not_main_motion(self):
        t = np.arange(50) / 25
        values = np.zeros((50, 3))
        values[10] = [0, 23, .01]
        peaks = rhythm.detect(t, values)
        self.assertEqual(peaks["底区"].tolist(), [10])
        self.assertEqual(peaks["主区"].size, 0)
        report = rhythm.report(t, 2, peaks, [], False)
        self.assertIn("底区 1 次", report)
        self.assertIn("未提供事件表", report)

    def test_rounding_at_30_fps(self):
        t = np.round(np.arange(40) / 30, 6)
        values = np.zeros((40, 3))
        values[[3, 19]] = [10, 0, .1]
        self.assertEqual(rhythm.detect(t, values)["主区"].tolist(), [3, 19])

    def test_density_and_tail(self):
        gaps, dense = rhythm.intervals([1, 1.6, 2.2, 2.8, 3.4], 12)
        self.assertEqual(dense, [[1, 3.4]])
        self.assertEqual(gaps[0], (3.4, 12))

    def test_reviewed_event(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "events.csv"
            file.write_text("time,level,action,cue\n1,L3,回脸,1.15\n", encoding="utf-8")
            events = rhythm.reviews(file, 2)
            t = np.arange(50) / 25
            peaks = rhythm.detect(t, np.zeros((50, 3)))
            report = rhythm.report(t, 2, peaks, events, True)
            self.assertIn("其中 L3 1 次", report)
            self.assertIn("-0.150s", report)
            with self.assertRaises(ValueError):
                rhythm.reviews(file, .5)


if __name__ == "__main__":
    unittest.main()
