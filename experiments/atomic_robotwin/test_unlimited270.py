import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import atomic_score
from compare_unlimited import add_panel, pair_stats
from queue270 import MODELS
from unlimited270 import remove_deadline


class Reassessment(unittest.TestCase):
    def test_beyond_diagnostic_limit(self):
        fake = SimpleNamespace(LIMIT=7500)
        with (
            patch.dict("sys.modules", link=fake),
            patch.object(atomic_score, "LIMIT", 7500),
        ):
            remove_deadline()
            self.assertEqual(fake.LIMIT, float("inf"))
            j = atomic_score.Judge("Pick", dict(p=[0, 0, 0], table=True, contact=False))
            j.count = 121 * atomic_score.HZ
            for _ in range(atomic_score.WINDOW):
                j.step(dict(p=[0, 0, 0.07], table=False, hold=True))
            self.assertEqual(j.first, 121 * atomic_score.HZ + atomic_score.WINDOW)

    def test_paired_change_and_report(self):
        def result(step):
            return dict(first=step, success=step > 0, ms=[1000], turns=1)

        pairs = [
            (result(0), result(7500)),
            (result(1), result(0)),
            (result(2), result(7501)),
        ]
        stats = pair_stats(pairs)
        self.assertEqual([stats[k] for k in ("gain", "loss", "late")], [1, 1, 1])
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "index.html"
            path.write_text(Path(__file__).with_name("robotwin.html.in").read_text())
            add_panel(path, dict.fromkeys(MODELS, pairs))
            self.assertIn('id="paired"', path.read_text())
            self.assertNotIn("30 秒内达到", path.read_text())
