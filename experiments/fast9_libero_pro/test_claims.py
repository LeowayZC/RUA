import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

from claims import claim_next


class TestClaims(unittest.TestCase):
    def test_same_manifest_two_replicas(self):
        keys = [f"task-{i}" for i in range(240)]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            records, claims = root / "records", root / "assigned"
            records.mkdir()
            claims.mkdir()
            for key in keys[:84]:
                (records / (key + ".json")).touch()
            barrier = Barrier(2)

            def work(gpu):
                mine = []
                while True:
                    key = claim_next(keys, records, claims, gpu)
                    if key is None:
                        return mine
                    if not mine:
                        barrier.wait(timeout=5)
                    mine.append(key)
                    (records / (key + ".json")).touch()

            with ThreadPoolExecutor(2) as pool:
                a, b = list(pool.map(work, (0, 1)))
            self.assertTrue(a and b)
            self.assertEqual(len(a) + len(b), 156)
            self.assertEqual(set(a + b), set(keys[84:]))
            self.assertEqual(len(list(claims.iterdir())), 156)

    def test_interrupted_episode_is_not_reissued(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(claim_next(["k"], root, root, 0), "k")
            self.assertIsNone(claim_next(["k"], root, root, 1))
            with self.assertRaises(ValueError):
                claim_next(["../escape"], root, root, 1)
