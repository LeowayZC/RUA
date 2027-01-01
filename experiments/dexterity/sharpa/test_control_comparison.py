"""Comparison integrity checks with synthetic, non-scored examples."""

import json
import tempfile
import unittest
from pathlib import Path

from control_comparison import SYSTEMS, load, summarize, report


class PairTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        for version in ["old", "new"]:
            (self.base / version).mkdir()
            for model in SYSTEMS:
                for i in range(1, 7):
                    for s in range(3):
                        p = self.base / version / f"{model}-{i}-{s}.json"
                        ok = i == 1 and s == int(version == "new")
                        p.write_text(json.dumps(dict(
                            model=model, task=i, seed=s, success=ok, start=f"{i}-{s}",
                            requests=2, infer=0.7, step=250, metric=1, cells=2,
                            errors=0, locked=0, arm_calls=0, finger_moves=1, grip_calls=0, blocks=1,
                            fresh=0, native=1, retained=0, rejected=0,
                        )))
        self.example = p

    def test_opposite_transitions(self):
        records = load(self.base)
        for m in SYSTEMS:
            stats, wins, losses = summarize(records, m)
            self.assertEqual([r["success"] for r in stats], [1, 1])
            self.assertEqual((wins, losses), (1, 1))
        page = report(records)
        self.assertEqual(page.count("新增通过 1 局"), 2)

    def test_reject_mismatch(self):
        x = json.loads(self.example.read_text())
        self.example.write_text(json.dumps(dict(x, start="changed")))
        with self.assertRaises(ValueError):
            load(self.base)

    def test_reject_missing(self):
        self.example.unlink()
        with self.assertRaises(ValueError):
            load(self.base)
