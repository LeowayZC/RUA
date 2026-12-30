import unittest
from paired_replay import FPS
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
