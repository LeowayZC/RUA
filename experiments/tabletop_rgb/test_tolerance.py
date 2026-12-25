import unittest

from tolerance import matched_errors, summarize


class ToleranceTest(unittest.TestCase):
    def test_common_returns_only(self):
        rows = [dict(id="a", V2_error_mm="0", R1_error_mm=".2"),
                dict(id="b", V2_error_mm=".1", R1_error_mm=""),
                dict(id="c", V2_error_mm=".4", R1_error_mm=".2")]
        self.assertEqual(matched_errors(rows), (2, .2, .2))
        with self.assertRaises(ValueError):
            matched_errors(rows + rows)

    def test_keep_recontact_separate(self):
        row = dict(id="a", mm=2, angle=0, lift=1, transport=1, strict=0, stable=1)
        result = summarize([row], [2], ["a"], [0])[2]
        self.assertEqual(result, dict(total=1, lift=1, transport=1, strict=0, stable=1))
        for rows in ([], [row, row], [dict(row, lift=0)], [dict(row, mm=3)]):
            with self.assertRaises(ValueError):
                summarize(rows, [2], ["a"], [0])
