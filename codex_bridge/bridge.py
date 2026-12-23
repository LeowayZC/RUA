"""Loopback-only adapter for two frozen RUA clients. Never execute the returned Python here."""
import argparse
import base64
import hmac
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

DEFAULT_MODEL = os.environ.get("RUA_CODEX_MODEL") or "gpt-6.3-astra"
DEFAULT_EFFORT = "high"
ROUTES = {f"/{name}/v1/chat/completions": name for name in ("fast", "pyrua")}
MAX_BYTES = 48 * 1024 * 1024
STRING = {"type": "string"}


def record(**fields):
    return {"type": "object", "properties": fields, "required": list(fields),
            "additionalProperties": False}


SCHEMA = record(content=STRING, calls={"type": "array", "items": record(
    name=STRING, arguments_json=STRING)})
INSTRUCTION = """Respond as the assistant for exactly one turn of this robot simulator transcript.
Use the provided messages in order and follow the supplied robot API and tool definitions.
Only propose calls for the simulator. Do not execute anything or use local tools.
Each attachment_index is 1-based in the order of the attached images.
Encode the assistant's visible text in content and its proposed tool calls in calls, in order.
Each arguments_json is a JSON-encoded object with the arguments specified by that tool.
Do not duplicate calls in content. Return an empty calls array if no tool is requested.
"""


def prepare(body, folder):
    if body.get("stream") or body.get("previous_response_id") or body.get("n", 1) != 1:
        raise ValueError("need a single non-streaming turn with full history")
    names = [t["function"]["name"] for t in body["tools"]]
    if sorted(names) != ["finish", "python"] or not body["messages"]:
        raise ValueError("expected the two RUA tools and a transcript")
    images, messages = [], []
    for message in body["messages"]:
        msg = dict(message)
        if isinstance(msg.get("content"), list):
            items = []
            for part in msg["content"]:
                if part["type"] == "text":
                    items.append(part)
                    continue
                if part["type"] != "image_url":
                    raise ValueError("unsupported content block")
                prefix, _, data = part["image_url"]["url"].partition(",")
                ext = {"data:image/png;base64": "png", "data:image/jpeg;base64": "jpg"}.get(prefix)
                if not ext or not data:
                    raise ValueError("only embedded PNG and JPEG are supported")
                dest = folder / f"frame-{len(images)+1:05d}.{ext}"
                dest.write_bytes(base64.b64decode(data, validate=True))
                images.append(dest)
                items.append({"attachment_index": len(images)})
            msg["content"] = items
        messages.append(msg)
    return INSTRUCTION + json.dumps({"tools": body["tools"], "messages": messages},
                                    ensure_ascii=False), images


def run_cli(prompt, images, folder, model, effort, timeout):
    schema = folder / "reply.schema.json"
    schema.write_text(json.dumps(SCHEMA))
    cmd = ["codex", "exec", "--ephemeral", "--ignore-user-config", "--no-subagents",
           "--skip-git-repo-check", "--sandbox", "read-only", "--disable", "shell_tool",
           "-c", 'web_search="disabled"', "-c", f'model_reasoning_effort="{effort}"',
           "--model", model, "--json", "--output-schema", str(schema)]
    for path in images:
        cmd += ["--image", str(path)]
    env = {k: v for k, v in os.environ.items() if k not in {
        "RUA_BRIDGE_TOKEN", "OPENAI_API_KEY", "CODEX_API_KEY", "OPENAI_BASE_URL"}}
    proc = subprocess.run(cmd + ["-"], input=prompt, cwd=folder, timeout=timeout,
                          text=True, capture_output=True, env=env)
    # Fail closed if Codex used tools of its own. Never send diagnostics to the policy.
    answer = usage = None
    for line in proc.stdout.splitlines():
        event = json.loads(line)
        kind = event["type"]
        if kind.startswith("item."):
            item = event["item"]
            if item["type"] not in {"agent_message", "reasoning"}:
                raise RuntimeError("unexpected CLI item: " + item["type"])
            if kind == "item.completed" and item["type"] == "agent_message":
                answer = item["text"]
        if kind == "turn.completed":
            usage = event.get("usage") or {}
        if kind == "turn.failed":
            raise RuntimeError("Codex turn failed; check login, quota and model access")
    if proc.returncode or answer is None or usage is None:
        raise RuntimeError(f"Codex did not finish (exit {proc.returncode}); check CLI and login")
    return json.loads(answer), usage


def completion(route, model, reply, counts):
    text = reply["content"]
    calls = []
    if not isinstance(text, str) or not isinstance(reply["calls"], list) or "<tool_call>" in text:
        raise ValueError("invalid response envelope")
    for entry in reply["calls"]:
        name, raw = entry["name"], entry["arguments_json"]
        args = json.loads(raw)
        if not isinstance(name, str) or not isinstance(args, dict):
            raise ValueError("invalid tool payload")
        if route == "pyrua":
            # Native qwen_layout.parse_tool_calls accepts Hermes JSON. Escape tag-like code.
            payload = json.dumps({"name": name, "arguments": args}, ensure_ascii=False)
            text += "\n<tool_call>" + payload.replace("<", r"\u003c") + "</tool_call>"
        else:
            calls.append({"id": "call_" + secrets.token_hex(8), "type": "function",
                          "function": {"name": name, "arguments": raw}})
    msg = {"role": "assistant", "content": text}
    if calls:
        msg["tool_calls"] = calls
    inp, out = counts.get("input_tokens", 0), counts.get("output_tokens", 0)
    return {"id": "chatcmpl-" + secrets.token_hex(10), "model": model,
            "object": "chat.completion", "created": int(time.time()),
            "choices": [{"index": 0, "message": msg,
                         "finish_reason": "tool_calls" if calls else "stop"}],
            "usage": {"prompt_tokens": inp, "completion_tokens": out, "total_tokens": inp+out,
                      "prompt_tokens_details": {"cached_tokens": counts.get("cached_input_tokens", 0)},
                      "completion_tokens_details": {"reasoning_tokens": counts.get("reasoning_output_tokens", 0)}}}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, status, payload):
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        server = self.server
        if self.path not in ROUTES:
            return self.send(404, {"error": "unknown route"})
        if not hmac.compare_digest(self.headers.get("Authorization", "").encode(),
                                   ("Bearer " + server.token).encode()):
            return self.send(401, {"error": "local token required"})
        start = time.monotonic()
        route = ROUTES[self.path]
        self.connection.settimeout(30)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= MAX_BYTES:
                return self.send(413, {"error": "body size outside limits"})
            body = json.loads(self.rfile.read(size))
            if body["model"] != server.model:
                return self.send(400, {"error": "model differs from pinned CLI model"})
            with tempfile.TemporaryDirectory(prefix="rua-turn-") as tmp:
                prompt, images = prepare(body, Path(tmp))
                reply, usage = run_cli(prompt, images, Path(tmp), server.model,
                                       server.effort, server.timeout)
                result = completion(route, server.model, reply, usage)
        except (ValueError, KeyError, TypeError, AttributeError, OSError, RuntimeError,
                subprocess.TimeoutExpired) as exc:
            print(f"{route}: {type(exc).__name__}: {exc if isinstance(exc, RuntimeError) else 'invalid or incomplete turn'}",
                  file=sys.stderr, flush=True)
            # Avoid automatic 429/5xx retries spending the subscription again.
            return self.send(422, {"error": "bridge failure; mark infrastructure error and check bridge"})
        print(json.dumps(dict(route=route, id=result["id"], model=server.model,
                              effort=server.effort, images=len(images), usage=usage,
                              elapsed_s=round(time.monotonic()-start, 3))), flush=True)
        self.send(200, result)


def serve(model, token, port=8765, effort=DEFAULT_EFFORT, timeout=300):
    if len(token) < 32 or not token.isascii() or not token.isalnum():
        raise ValueError("set RUA_BRIDGE_TOKEN to a fresh random hex token of >=32 characters")
    server = HTTPServer(("127.0.0.1", port), Handler)
    server.model, server.token, server.effort, server.timeout = model, token, effort, timeout
    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--effort", choices=["low", "medium", "high"], default=DEFAULT_EFFORT)
    parser.add_argument("--timeout", type=int, default=300)
    opts = parser.parse_args()
    with serve(token=os.environ.get("RUA_BRIDGE_TOKEN", ""), **vars(opts)) as server:
        print("RUA bridge listening on", server.server_address, server.model, server.effort, file=sys.stderr)
        server.serve_forever()
