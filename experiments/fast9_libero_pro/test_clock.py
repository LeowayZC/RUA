"""Run with python -m unittest discover -s experiments/fast9_libero_pro."""
import json
from pathlib import Path
import tempfile
import unittest

from paired_report import compare, report
from rua_clock import episode


class ClockTest(unittest.TestCase):
    def test_closed_loop(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for sub in ["records", "times", "run"]:
                (root / sub).mkdir()
            (root / "records/k.json").write_text(json.dumps(dict(
                key="k", infra=False, trace_ok=True, episode="run", requests=[{}, {}],
                success=True, steps=12, sim_s=0.6)))

            def log(name, items):
                (root / name).write_text("".join(json.dumps(x) + "\n" for x in items))

            log("times/k.jsonl", [dict(key="k", turn=i, count=1, backend_http_s=0.5,
                 server_s=0.4, ttft_s=0.1, decode_s=0.3, proposed=7, accepted=4,
                 output_tokens=6) for i in (1, 2)])
            log("run/events.jsonl", [
                dict(kind="start", t=9), dict(kind="request", status=200),
                dict(kind="reply", turn=1, t=9.6),
                dict(kind="robot_call_timing", s=0.7, t=0.05),
                dict(kind="tool_call_timing", turn=1, t=10.6, s=1,
                     physics_s=0.2, observation_s=0.3),
                dict(kind="request", status=200), dict(kind="reply", turn=2, t=11.2),
                dict(kind="tool_call_timing", turn=2, t=11.5, s=0.3,
                     physics_s=0.1, observation_s=0)])
            log("run/cells.jsonl", [dict(turn=1, step_before=0, step_after=10),
                                    dict(turn=2, step_before=10, step_after=12)])
            rows = episode(root, "k")
            self.assertAlmostEqual(sum(r["total_s"] for r in rows), 2.5)
            self.assertAlmostEqual(rows[0]["tool_s"], 0.5)
            self.assertAlmostEqual(rows[1]["feedback_overhead_s"], 0.1)
            self.assertAlmostEqual(rows[0]["action_s"], 0.5)
            log("run/cells.jsonl", [dict(turn=1, step_before=1, step_after=12)])
            with self.assertRaisesRegex(ValueError, "step gap"):
                episode(root, "k")

    def test_pairing(self):
        game = dict(success="1", turns=2, proposed=0, accepted=0,
                    model_s=1, tool_s=0.25, feedback_overhead_s=0.25, action_s=1, total_s=2.5)
        a = {"a": game, "b": dict(game, success="0"), "c": game}
        b = {"b": game, "a": game}
        with self.assertRaises(ValueError):
            compare(a, b)
        result = compare(a, b, partial=True)
        self.assertEqual(result["matched"]["baseline"]["n"], 2)
        self.assertEqual(result["both_successful"]["dflash"]["n"], 1)
        full = {str(i): game for i in range(240)}
        old = {str(i): game for i in range(171)}
        result = report(old, full, full, 171)
        self.assertEqual(result["9b_plain"]["matched"]["dflash"]["n"], 171)
        self.assertEqual(result["27b_dflash2"]["matched"]["dflash"]["n"], 240)
        with self.assertRaises(ValueError):
            report(old, full, full)
        with self.assertRaises(ValueError):
            report(old, old, full, 171)
