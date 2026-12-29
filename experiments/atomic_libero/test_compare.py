import unittest

from compare import HZ, timeline


class Timelines(unittest.TestCase):
    def test_initial_repeated_and_final(self):
        events = timeline(dict(steps=2, calls=[
            dict(step=0, ms=100), dict(step=0, ms=75), dict(step=2, ms=75),
        ]))
        self.assertEqual(len(events), HZ + 7)
        self.assertEqual([x[:3] for x in events[:7]], [
            (0, 1, 100), (0, 1, 100), (0, 2, 75), (0, 2, 75),
            (0, 2, 0), (1, 2, 0), (2, 3, 75),
        ])
        self.assertEqual(events[-HZ:], [(2, 3, None, 0.25)] * HZ)

    def test_bad_request(self):
        for step, ms in [(3, 1), (-1, 10), (1, 0)]:
            with self.assertRaises(ValueError):
                timeline(dict(steps=2, calls=[dict(step=step, ms=ms)]))
        with self.assertRaises(ValueError):
            timeline(dict(steps=2, calls=[dict(step=2, ms=5), dict(step=1, ms=10)]))
