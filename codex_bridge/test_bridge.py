"""Real HTTP clients and PyRUA loop; deterministic Codex subprocess substitute, no GPU or quota."""
import ast
import base64
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import bridge

ROOT = Path(__file__).resolve().parents[1]
FAST = ROOT / "Fast-RUA/harness/src"
sys.path[:0] = [str(FAST), str(ROOT / "PyRUA-Lean/src")]
from rua_harness.runtime.llm import Gateway, GatewayError
from pyrualean.arms import ArmResult
from pyrualean.harness import coder_tools
from pyrualean.openai_runtime import run_openai_agent
from pyrualean.qwen_layout import parse_tool_calls

# Read the exact tool definitions without importing cv2 or simulator packages.
tree = ast.parse((FAST / "rua_harness/runtime/episode.py").read_text())
TOOLS = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
             and getattr(n.targets[0], "id", None) == "TOOLS")
KEY = "f" * 64
MODEL = "fixture-model"
CODE = 'print("hello")\n# preserve <tag>\n'
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")


def reply(name, **args):
    return {"content": "", "calls": [{"name": name, "arguments_json": json.dumps(args)}]}


class Toolkit:
    def __init__(self):
        self.robo = SimpleNamespace(_reported_success=lambda: False)
        self.turns, self.finish, self.turn_budget_exhausted = [], None, False

    def get_tools_spec(self):
        return coder_tools()

    def execute_tool(self, name, args):
        if name == "finish":
            self.finish = args
            return ArmResult({"ok": True})
        self.turns.append(args)
        return ArmResult({"stdout": "test-feedback"}, [PNG])


class Tests(unittest.TestCase):
    def setUp(self):
        self.requests, self.answers = [], []
        self.http = bridge.serve(MODEL, KEY, 0)
        self.base = "http://127.0.0.1:%d" % self.http.server_port
        self.thread = threading.Thread(target=self.http.serve_forever, args=(0.02,), daemon=True)
        self.thread.start()
        self.addCleanup(self.http.server_close)
        self.addCleanup(self.http.shutdown)
        self.enterContext(patch.dict(os.environ, {"NO_PROXY":"127.0.0.1","no_proxy":"127.0.0.1",
                                                 "PYRUA_REUSE_RESPONSES":"0"}))
        self.enterContext(patch.object(bridge.subprocess, "run", side_effect=self.fake_cli))

    def fake_cli(self, cmd, **kw):
        raw = kw["input"].removeprefix(bridge.INSTRUCTION)
        images = [Path(cmd[i+1]).read_bytes() for i, opt in enumerate(cmd) if opt == "--image"]
        self.requests.append((json.loads(raw), images, cmd))
        if not self.answers:
            raise RuntimeError("unexpected CLI request")
        item = self.answers.pop(0)
        events = [{"type":"item.completed", "item":{"type":"agent_message","text":json.dumps(item)}},
                  {"type":"turn.completed","usage":{"input_tokens":42,"output_tokens":10}}]
        return subprocess.CompletedProcess(cmd, 0, stdout="\n".join(map(json.dumps,events)))

    def gateway(self, key=KEY):
        gw = Gateway(self.base+"/fast/v1", key, MODEL, stream=False, retries=0)
        self.addCleanup(gw.close)
        return gw

    def test_fast_http(self):
        gw = self.gateway()
        self.answers = [reply("python",code=CODE),reply("finish",status="stuck",summary="test")]
        messages = [{"role":"system","content":"frozen"},{"role":"user","content":[
            {"type":"image_url","image_url":{"url":"data:image/jpeg;base64,/9j/2Q=="}}]}]
        first = gw.ask(messages, TOOLS, deadline=time.monotonic()+10)
        self.assertEqual(first.usage["prompt"],42)
        self.assertEqual(json.loads(first.calls[0]["function"]["arguments"])["code"],CODE)
        messages.extend([first.raw_message, {"role":"tool","content":"test-feedback",
                                              "tool_call_id":first.calls[0]["id"]}])
        final = gw.ask(messages, TOOLS, deadline=time.monotonic()+10)
        self.assertEqual(final.calls[0]["function"]["name"],"finish")
        req, images, cmd = self.requests[1]
        self.assertEqual(images,[b"\xff\xd8\xff\xd9"])
        self.assertEqual(req["messages"][-1],messages[-1])
        self.assertEqual(req["tools"],TOOLS)
        self.assertIn("--ephemeral",cmd)
        self.assertIn('model_reasoning_effort="high"',cmd)

    def test_pyrua_native_loop(self):
        self.answers = [reply("python",code=CODE), reply("finish",status="success",summary="done")]
        kit = Toolkit()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"head.png"
            path.write_bytes(PNG)
            result = run_openai_agent("frozen", [path], kit, model=MODEL,
                base_url=self.base+"/pyrua/v1", api_key=KEY, max_turns=4, budget_s=15,
                out_dir=folder, thinking=False, max_replies=3, retries=0)
        self.assertEqual(kit.turns,[{"code":CODE}])
        self.assertEqual(kit.finish["status"],"success")
        self.assertEqual(result["requests"],2)
        self.assertEqual(result["input_tokens"],84)
        self.assertFalse(result["warnings"])
        req, images, cmd = self.requests[1]
        self.assertEqual(images,[PNG,PNG])
        self.assertIn("test-feedback",str(req["messages"][-1]))
        self.assertIn("<tool_response>",str(req["messages"][-1]))
        self.assertIn("<tool_call>",req["messages"][-2]["content"])

    def test_auth(self):
        with self.assertRaises(GatewayError):
            self.gateway("wrong").ask([{"role":"user","content":"x"}],TOOLS,deadline=time.monotonic()+5)
        self.assertFalse(self.requests)

    def test_many_calls_and_escape(self):
        code = 's = "</tool_call>"'
        answer = reply("python",code=code)
        answer["calls"] += reply("finish",status="failure",summary="test")["calls"]
        msg = bridge.completion("pyrua",MODEL,answer,{})["choices"][0]["message"]
        calls = parse_tool_calls(msg["content"])
        self.assertEqual(len(calls),2)
        self.assertEqual(json.loads(calls[0]["function"]["arguments"]),{"code":code})

    def test_refuse_remote_images(self):
        with self.assertRaises(ValueError):
            bridge.prepare({"tools":TOOLS,"messages":[{"role":"user","content":[
                {"type":"image_url","image_url":{"url":"https://example.com"}}]}]},Path("."))
