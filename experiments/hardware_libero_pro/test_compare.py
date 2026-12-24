import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from compare import load, manifest, metrics, save


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.keys = manifest()[:2]
        self.fast = dict(key="fast-libero_spatial_swap_t1-s20", turns=1, success=1,
                         proposed=20, engine_s=.45, model_s=.5, tool_s=.1,
                         feedback_overhead_s=.2, action_s=1, total_s=1.8)

    def test_require_full_pairs(self):
        save(self.folder / "fast27.csv", [self.fast])
        with self.assertRaises(ValueError):
            load(self.folder, "fast27", self.keys)
        rows = load(self.folder, "fast27", self.keys, partial=True)
        self.assertEqual(list(rows), self.keys[:1])
        for invalid in [dict(proposed=0), dict(total_s=2), dict(success=2), dict(key="unknown")]:
            save(self.folder / "fast27.csv", [dict(self.fast, **invalid)])
            with self.assertRaises(ValueError):
                load(self.folder, "fast27", self.keys, partial=True)

    def test_weight_by_turn_and_reject_duplicates(self):
        b = dict(self.fast, key="fast-libero_object_object_t9-s20", success=0,
                 model_s=3, engine_s=2.85, turns=3, total_s=4.3)
        path = self.folder / "fast9.csv"
        save(path, [b, self.fast])
        result = metrics(load(self.folder, "fast9", self.keys), self.keys)
        self.assertEqual(result["pct"], 50)
        self.assertEqual(result["call_ms_per_turn"], 875)
        self.assertAlmostEqual(result["e2e_s"], 3.05)
        save(path, [b, b])
        with self.assertRaises(ValueError):
            load(self.folder, "fast9", self.keys)

    def test_async_overlap(self):
        key = self.keys[0]
        a = dict(key=key, success=1, turns=1, same_images=1, avg_inference_ms=450,
                 wait_s=.1, execution_s=1, episode_s=1.1)
        save(self.folder / "async.csv", [a])
        t = dict(key=key, turn=1, inference_ms=450, forecast_wall_ms=200, update_wall_ms=300)
        save(self.folder / "async_turns.csv", [t])
        result = load(self.folder, "async", [key])[key]
        self.assertEqual(result["call_ms"], 500)
        self.assertEqual(result["total_s"], 1.1)
        save(self.folder / "async_turns.csv", [t, t])
        with self.assertRaises(ValueError):
            load(self.folder, "async", [key])

    def test_cross_host_images(self):
        from compare import cross_host_images
        p = self.folder / "image_audit.csv"
        a, b = self.keys
        rows = [dict(key=a, agentview=1, wrist=0), dict(key=b, agentview=1, wrist=1)]
        save(p, rows)
        self.assertEqual(cross_host_images(p, self.keys), {a: 0, b: 1})
        save(p, rows[:1])
        with self.assertRaises(ValueError):
            cross_host_images(p, self.keys)
