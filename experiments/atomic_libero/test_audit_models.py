"""Regression tests for paired starts, raw timing and scoring."""

import json
import tempfile
import unittest
from pathlib import Path
from audit_models import MODELS, SKILLS, stats, audit
from test_score import carton
from score import evaluate


class AuditTests(unittest.TestCase):
    def test_weight_requests_across_failures(self):
        a = stats(
            [
                dict(
                    req=[[0, 10, 100, 2, "stop", 1]],
                    reason="success",
                    success=True,
                    video=2,
                ),
                dict(
                    req=[[0, 20, 100, 3, "stop", 1], [2, 90, 140, 4, "length", 2]],
                    reason="invalid_action",
                    success=False,
                    video=3,
                ),
            ]
        )
        self.assertEqual(
            (a["requests"], a["success"], a["mean"], a["p50"], a["p95"]),
            (3, 1, 40, 20, 83),
        )

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path = Path(d.name)
        plan = [
            dict(
                skill=s,
                variant=i,
                index=j,
                scene=str(i),
                start_sha256=f"{s}{i}{j}",
                assets=["scene", "init"],
            )
            for s in SKILLS
            for i in range(3)
            for j in (20, 21, 22)
        ]
        (self.path / "manifest.json").write_text(json.dumps(plan))
        for m in ("cos", "rl"):
            (self.path / m).mkdir()
            e = dict(
                plan[0],
                model=MODELS[m],
                case="Pick_0_20",
                start=plan[0]["start_sha256"],
                instruction="pick",
                prehold="empty",
                initial=carton(),
                rows=[],
                reason="invalid_action",
                calls=[
                    dict(
                        step=0,
                        t0=0,
                        t1=12000000,
                        ms=12.0,
                        model=MODELS[m],
                        usage=dict(prompt_tokens=100, completion_tokens=2),
                        choice=dict(finish_reason="stop"),
                        images=2,
                    )
                ],
                **evaluate("Pick", carton(), []),
            )
            self.file = self.path / m / "Pick_0_20.json"
            self.file.write_text(json.dumps(e))

    def test_partial_excludes_missing(self):
        data = audit(self.path, partial=True)
        self.assertEqual(len(data["samples"]), 2)
        self.assertEqual(data["table"]["rl"]["All"]["success"], 0)
        self.assertEqual(data["table"]["rl"]["All"]["count"], 1)
        self.assertFalse(data["table"]["ft9"]["All"])
        with self.assertRaises(FileNotFoundError):
            audit(self.path)

    def test_reject_changed_start_or_score(self):
        original = self.file.read_text()
        for change in [
            dict(start="other"),
            dict(instruction="different"),
            dict(prehold="different"),
            dict(success=True),
            dict(calls=[]),
        ]:
            with self.subTest(change=change):
                self.file.write_text(json.dumps(dict(json.loads(original), **change)))
                with self.assertRaises(ValueError):
                    audit(self.path, partial=True)

    def test_reject_inconsistent_latency(self):
        e = json.loads(self.file.read_text())
        e["calls"][0]["ms"] = 42
        self.file.write_text(json.dumps(e))
        with self.assertRaises(ValueError):
            audit(self.path, partial=True)
