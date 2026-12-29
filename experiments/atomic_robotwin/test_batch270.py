import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from report270 import generate, summary, table
from queue270 import MODELS, TASKS
from audit270 import collect, decode


class Metrics(unittest.TestCase):
    def setUp(self):
        self.rows = [
            dict(name="f9", key="Pick_0_100000", turns=1, ms=[1000], success=True),
            dict(
                name="f9",
                key="Pick_1_100000",
                turns=3,
                ms=[2000, 3000, 4000],
                success=False,
            ),
        ]

    def test_weight_by_request(self):
        s = summary(self.rows)
        self.assertEqual(s["pct"], 50)
        self.assertEqual(s["turns"], 2)
        self.assertEqual(s["latency"], 2500)
        self.assertEqual(s["requests"], 4)
        t = table(self.rows)
        self.assertEqual(t["f9"]["Pick"], s)
        self.assertIsNone(t["f9"]["Open"])
        self.assertIsNone(t["cpt"][""])

    def test_incomplete_matrix(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            rows = self.rows
            rows[0]["text"] = "</script>"
            (root / "metrics.json").write_text(json.dumps(rows))
            generate(root)
            text = (root / "index.html").read_text()
            self.assertEqual(text.count("</script>"), 1)
            self.assertNotIn("/*DATA*/", text)
            (root / "metrics.json").write_text(json.dumps(rows * 2))
            with self.assertRaises(AssertionError):
                generate(root)

    def test_pairing(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            cases = {
                f"{s}_{v}_{k}": str(i * 9 + v * 3 + k)
                for i, s in enumerate(TASKS)
                for v in range(3)
                for k in range(3)
            }
            (root / "cases.json").write_text(json.dumps(cases))
            for name in MODELS:
                p = root / name / "Pick_0_0"
                p.mkdir(parents=True)
                row = dict(
                    self.rows[0],
                    attempt="a",
                    key="Pick_0_0",
                    text="wrong" if name == "rl" else "left",
                    start="same",
                    case_id="0",
                    first=200,
                    steps=210,
                    actions=1,
                    end="success",
                    wall_s=2,
                )
                (p / "result.json").write_text(json.dumps(row))
            with patch("audit270.validate"), self.assertRaises(AssertionError):
                collect(root, "unused")

    def test_decode_rejects_truncation(self):
        with patch("audit270.subprocess.run") as run:
            run.return_value.stdout = "frame=2\\nout_time_us=80000\\n".replace(
                "\\n", "\n"
            )
            decode(Path("test.mp4"), 2, "ffmpeg")
            with self.assertRaises(ValueError):
                decode(Path("test.mp4"), 3, "ffmpeg")
