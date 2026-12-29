import unittest
from types import SimpleNamespace
import atomic_score as score
from budget_probe import set_limit
from restore_hold import restore


class Diagnostics(unittest.TestCase):
    def test_late_pick(self):
        start = dict(p=[0, 0, 0], table=True, contact=False, hold=False)
        lifted = dict(p=[0, 0, 0.06], table=False, contact=True, hold=True)
        self.addCleanup(set_limit, score.LIMIT // score.HZ)
        for limit, expected in [(30, 0), (120, 30 * score.HZ + score.WINDOW)]:
            set_limit(limit)
            j = score.Judge("Pick", start)
            for _ in range(30 * score.HZ):
                j.step(start)
            for _ in range(score.WINDOW):
                j.step(lifted)
            self.assertEqual(j.first, expected)

    def test_only_one_hand_changes(self):
        d = SimpleNamespace(grip_goal=dict(left=0.74, right=1.0), grasped=False)
        initial = dict(left=dict(grip_command=0), right=dict(grip_command=1))
        self.assertEqual(restore(d, initial, initial), {"left": [0.74, 0.0]})
        self.assertFalse(d.grasped)
        self.assertEqual(d.grip_goal, dict(left=0.0, right=1.0))
        with self.assertRaises(ValueError):
            restore(d, initial, initial)

    def test_reject_ambiguous_without_mutation(self):
        d = SimpleNamespace(grip_goal=dict(left=0.74, right=0.24))
        initial = dict(left=dict(grip_command=0), right=dict(grip_command=0))
        with self.assertRaises(ValueError):
            restore(d, initial, initial)
        self.assertEqual(d.grip_goal, dict(left=0.74, right=0.24))
