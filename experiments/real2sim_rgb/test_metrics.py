import unittest
from metrics import measure, summarize


class MetricsTest(unittest.TestCase):
    def setUp(self):
        self.row = dict(split="test", ep="a", view="head", part="hand", t=1,
                        n_v2=250, n_p2=200, n_fixed=240, V2=4, P2=2, fixed=1)

    def test_shared_filter(self):
        rows = [self.row, dict(self.row, t=2, n_p2=199, V2=12),
                dict(self.row, t=3, V2=2), dict(self.row, split="fit")]
        result = summarize(rows)["head"]
        self.assertEqual((result["valid"], result["total"]), (2, 3))
        self.assertEqual(result["mean_px"], [3, 2, 1])

    def test_bad_data(self):
        for rows in ([self.row] * 2, [dict(self.row, fixed="nan")],
                     [dict(self.row, n_fixed=1)], []):
            with self.assertRaises(ValueError):
                summarize(rows)

    def test_image_shift(self):
        import numpy as np

        mask = np.zeros((480, 640), dtype=np.uint8)
        mask[120:360, 160:480] = 1
        rgb = np.repeat((mask * 255)[:, :, None], 3, axis=2)
        same, moved = measure(rgb, [mask, np.roll(mask, 15, axis=1)])
        self.assertLess(same[1], 1.1)
        self.assertGreater(moved[1], 5)
        with self.assertRaises(ValueError):
            measure(rgb * 0, [mask])
