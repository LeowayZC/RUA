"""Offline contract tests using synthetic image bytes and a fake transport."""

import base64
import json
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import client
import probe

ROOT = probe.fast_root()
MODEL = "fast-rua-27b-real"
TOOLS = probe.tool_schema(ROOT)
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIW2P4//8/AwAI/AL+KDvQ2AAAAABJRU5ErkJggg=="
)


def reply(name="python", **kwargs):
    calls = [
        {
            "type": "function",
            "function": {"name": name, "arguments": json.dumps(kwargs)},
        }
    ]
    return {
        "choices": [{"finish_reason": "tool_calls", "message": {"tool_calls": calls}}],
        "model": MODEL,
        "usage": {"prompt_tokens": 30, "completion_tokens": 10, "total_tokens": 40},
    }


class Fake:
    def __init__(self, requests=0, accepted=9, proposed=14):
        self.requests = requests
        self.accepted = accepted
        self.proposed = proposed
        self.prompts = []

    def __call__(self, port, api, payload=None, timeout=15):
        if api == "/v1/models":
            return {"data": [{"id": MODEL}]}
        if api == "/":
            return {
                "model": MODEL,
                "ready": True,
                "upstream": "http://127.0.0.1:18080" + probe.CHAT,
            }
        if api == "/health":
            return {"ok": True}
        if api == "/metrics":
            counts = {
                "requests": 1,
                "ttft_count": 1,
                "ttft_s": 0.1,
                "engine_s": 0.32,
                "proposed": self.proposed,
                "accepted": self.accepted,
                "drafts": 2,
            }
            return "\n".join(
                "vllm:"
                + probe.METRICS[k]
                + '{model_name="fast-rua-27b-real"} '
                + str(self.requests * v)
                for k, v in counts.items()
            )
        if api == probe.CHAT:
            self.prompts.append(json.loads(payload))
            self.requests += 1
            return reply(code="raise RuntimeError('this cell must never execute')")
        raise AssertionError("unexpected endpoint")


def options():
    frame = Mock(spec=Path)
    frame.read_bytes.return_value = PNG
    return SimpleNamespace(
        repeats=3,
        max_tokens=256,
        fast_root=ROOT,
        image=[frame],
        model=MODEL,
        gateway_port=48710,
        vllm_port=18080,
        timeout=15,
        sam3_port=18300,
        metric_wait=0,
        prompt="inspect",
    )


class ProbeTest(unittest.TestCase):
    def setUp(self):
        block = patch(
            "http.client.HTTPConnection", side_effect=AssertionError("Network disabled")
        )
        block.start()
        self.addCleanup(block.stop)

    def test_fast_root_environment(self):
        with patch.dict(os.environ, {"FAST_RUA_ROOT": "alternative-reference"}):
            self.assertEqual(probe.fast_root(), Path("alternative-reference"))

    def test_native_client(self):
        with patch.object(sys, "path", [str(ROOT / "harness/src"), *sys.path]):
            from rua_harness.runtime.llm import Gateway

            with (
                patch.object(probe, "fetch", Fake()),
                patch.object(Gateway, "_post", return_value=(
                    200, reply(code="raise AssertionError('never run')"), None
                )) as post,
                patch.object(Gateway, "_post_stream", side_effect=AssertionError),
            ):
                report = client.run(options())
            self.assertEqual(report["executed_tools"], 0)
            self.assertEqual(report["call_names"], ["python"])
            self.assertEqual(report["usage"]["completion"], 10)
            self.assertEqual(json.loads(post.call_args.args[0])["tools"], TOOLS)

    def test_calls(self):
        result = {"ok": False, "requests": []}
        transport = Fake(requests=9)
        with patch.object(probe, "fetch", transport):
            probe.run(options(), result)
        self.assertTrue(result["ok"])
        self.assertEqual(len(transport.prompts), 3)
        for x in transport.prompts:
            self.assertEqual(x["model"], MODEL)
            self.assertEqual(x["tools"], TOOLS)
            self.assertEqual(x["tool_choice"], "auto")
            image = x["messages"][1]["content"][1]["image_url"]["url"]
            self.assertEqual(
                image, "data:image/png;base64," + base64.b64encode(PNG).decode()
            )
        self.assertEqual((result["accepted"], result["proposed"]), (27, 42))
        self.assertEqual(result["mean_engine_ms"], 320.0)
        self.assertEqual(result["executed_tools"], 0)

    def test_refuse_mismatched_model(self):
        with self.assertRaises(ValueError):
            probe.validate(reply(code="pass"), "other", TOOLS)

    def test_finish(self):
        message = reply("finish", status="stuck", summary="none")
        self.assertEqual(probe.validate(message, MODEL, TOOLS)["tools"], ["finish"])
        with self.assertRaises(ValueError):
            probe.validate(
                reply("finish", status="success", summary="none"), MODEL, TOOLS
            )

    def test_invalid_python_and_extra_args(self):
        for x in [
            reply(code="not valid !"),
            reply(code="pass", extra="x"),
            reply("move", code="pass"),
            reply(code=""),
        ]:
            with self.assertRaises((SyntaxError, ValueError)):
                probe.validate(x, MODEL, TOOLS)

    def test_truncation_and_usage(self):
        truncated = reply(code="pass")
        truncated["choices"][0]["finish_reason"] = "length"
        inconsistent = reply(code="pass")
        inconsistent["usage"]["total_tokens"] = 100
        for x in (truncated, inconsistent):
            with self.assertRaises(ValueError):
                probe.validate(x, MODEL, TOOLS)

    def test_metric_concurrency_and_missing(self):
        for n in (0, 2):
            with (
                patch.object(probe, "fetch", Fake(requests=n)),
                self.assertRaises(ValueError),
            ):
                probe.deltas(18080, {}, 0)
        with (
            patch.object(probe, "fetch", return_value=""),
            self.assertRaises(ValueError),
        ):
            probe.deltas(18080, {}, 0)
        with (
            patch.object(probe, "fetch", Fake(requests=2)),
            self.assertRaisesRegex(ValueError, "Incomplete baseline"),
        ):
            probe.deltas(18080, {"requests": 1, "ttft_count": 1}, 0)

    def test_zero_or_inconsistent_speculation(self):
        for accepted, proposed in [(0, 0), (0, 14), (15, 14), (2.5, 14)]:
            with (
                patch.object(
                    probe, "fetch", Fake(accepted=accepted, proposed=proposed)
                ),
                self.assertRaises(ValueError),
            ):
                probe.run(options(), {"ok": False, "requests": []})


if __name__ == "__main__":
    unittest.main()
