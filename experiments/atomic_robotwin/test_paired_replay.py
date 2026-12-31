import unittest
from paired_replay import FPS, request_gaps
from render_replay import spans, frames


class Timing(unittest.TestCase):
    def setUp(self):
        self.r = dict(
            ms=[120.0, 200.0, 100.0],
            turns=3,
            calls=[dict(step=n) for n in [0, 0, 37]],
            steps=50,
            states=list(range(7)),
            elapsed=0.62,
        )

    def test_calls_at_same_step(self):
        phases = list(spans(self.r))
        self.assertEqual([p[-1] for p in phases], [True, True, False, True, False])
        self.assertAlmostEqual(phases[3][0], 0.468)
        self.assertAlmostEqual(phases[-1][1], 0.62)
        self.assertTrue(
            all(abs(a[1] - b[0]) < 1e-9 for a, b in zip(phases, phases[1:]))
        )

    def test_pause_and_final(self):
        seq = list(frames(self.r, FPS * 2))
        self.assertEqual([s[0] for s in seq[:8]], [0] * 8)
        self.assertEqual([s[0] for s in seq[12:15]], [3] * 3)
        self.assertTrue(
            all(abs(s[3] + s[4] - i / FPS) < 1e-8 for i, s in enumerate(seq[:-1]))
        )
        self.assertEqual(seq[-1], (6, 2, None, 0.42, 0.2))

    def test_unsorted(self):
        self.r["calls"][1]["step"] = 45
        with self.assertRaises(ValueError):
            list(spans(self.r))


class RequestClock(unittest.TestCase):
    def test_short_request_late_epoch(self):
        # The first pause pins the recording offset above 0.9 s.
        requests = [dict(t=3, seconds=1.0), dict(t=5, seconds=0.3)]
        self.assertEqual(request_gaps([0, 2.95, 4.1, 5.5, 6.2], requests, 0), (1, 3))

    def test_reject_missing_or_uncertain_gap(self):
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            request_gaps([0, 1, 2], [dict(t=0.8, seconds=0.2)], 0)
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            request_gaps([0, 1, 2], [dict(t=1.7, seconds=1.6)], 0)
