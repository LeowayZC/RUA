from dataclasses import replace
import unittest

from score import Sample, score


def example():
    return [Sample(i, (min(80., max(0., (i-100)/5)), 0.), 30. if 100 <= i < 500 else 0.,
                   (0., 0., max(0., (i-650)/10)), not 100 <= i < 500,
                   50 <= i < 650, 50 <= i < 630, False, True, 0., 0., 0.)
            for i in range(1800)]


class TransferTest(unittest.TestCase):
    def test_success(self):
        result = score(example(), 600)
        self.assertTrue(result["success"])
        self.assertEqual(result["high_ms"], 400)
        self.assertEqual(result["final_mm"], 80)
        self.assertEqual(result["land_ms"], 500)

    def test_invalid_transfer(self):
        for i, change in [
            (250, dict(height_mm=0)), (300, dict(opposed=False)),
            (600, dict(assisted=True)), (700, dict(inside=False)),
            (750, dict(right=True)), (900, dict(tilt_deg=8)),
            (1799, dict(wrist_mm=(0., 0., 0.))), (1720, dict(spin_rad_s=.2)),
        ]:
            with self.subTest(change=change):
                rows = example()
                rows[i] = replace(rows[i], **change)
                self.assertFalse(score(rows, 600)["success"])

    def test_push_return_or_drop(self):
        rows = example()
        self.assertFalse(score([replace(r, table=True) for r in rows], 600)["success"])
        self.assertFalse(score([replace(r, xy_mm=(0., 0.)) for r in rows], 600)["success"])
        self.assertFalse(score(rows, 400)["success"])

    def test_gaps(self):
        rows = example()
        with self.assertRaises(ValueError):
            score(rows[:300] + rows[301:], 600)
