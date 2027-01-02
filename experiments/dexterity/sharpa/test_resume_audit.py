"""Only synthetic metadata is used here."""

import json
import tempfile
import unittest
from pathlib import Path

from resume_audit import classify


class AuditTest(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.case = Path(root.name) / "T01-L0-S0"
        self.model = "Fast-RUA-27B-Real"

    def status(self):
        return classify(self.case, self.model, "release")[0]

    def test_missing_and_partial(self):
        self.assertEqual(self.status(), "missing")
        self.case.mkdir()
        with self.assertRaises(ValueError):
            self.status()

    def test_gateway(self):
        self.case.mkdir()
        (self.case / "pending.json").write_text('{"reason":"invalid episode"}')
        invalid = self.case / "invalid.json"
        invalid.write_text('{"errors":["connection failed"]}')
        self.assertEqual(self.status(), "manual")
        invalid.write_text('{"errors":["maximum context length (65536)"]}')
        self.assertEqual(self.status(), "retry_context")

    def test_ora(self):
        self.case.mkdir()
        (self.case / "pending.json").write_text(
            '{"reason":"not enough remaining context for the observation, attachment and prompt"}'
        )
        self.assertEqual(self.status(), "manual")
        self.model = "Ora-BF16"
        self.assertEqual(self.status(), "retry_context")

    def test_immutable(self):
        self.case.mkdir()
        record = dict(task=1, level=0, seed=0, diagnostics="release",
                      result=dict(model=self.model, success=False), score=dict(success=False))
        (self.case / "scored.json").write_text(json.dumps(record))
        self.assertEqual(self.status(), "locked")
        with self.assertRaises(ValueError):
            classify(self.case, self.model, "other")
        (self.case / "pending.json").write_text("{}")
        with self.assertRaises(ValueError):
            self.status()
