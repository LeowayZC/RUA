"""Read-only Fast-RUA client check through a loopback SSH tunnel.

The official gateway records the request. Use an approved test image only.
This script never creates a robot session or runs any model output.
"""

import argparse
import json
import sys
import time
from pathlib import Path

import probe


def run(args):
    gateway = probe.fetch(args.gateway_port, "/")
    probe.check(
        gateway.get("ready") is True and gateway.get("model") == args.model,
        "Unexpected gateway model",
    )
    probe.check(
        probe.fetch(args.sam3_port, "/health").get("ok") is True,
        "SAM3 unhealthy",
    )
    tools = probe.tool_schema(args.fast_root)
    images = [probe.image_data(path)[0] for path in args.image]
    request = probe.build_request(args, tools, images)
    sys.path.insert(0, str(args.fast_root.resolve() / "harness" / "src"))
    from rua_harness.runtime.llm import Gateway

    client = Gateway(
        f"http://127.0.0.1:{args.gateway_port}/v1",
        "local-test",
        args.model,
        stream=False,
        max_tokens=args.max_tokens,
        reasoning_effort=None,
        retries=0,
        request_timeout_s=120,
    )
    try:
        reply = client.ask(request["messages"], tools, deadline=time.monotonic() + 120)
    finally:
        client.close()
    probe.check(reply.finish_reason in {"stop", "tool_calls"}, "Incomplete reply")
    names = [c["function"]["name"] for c in reply.calls]
    probe.check("python" in names, "Missing Python call")
    return {
        "gateway_model": gateway["model"],
        "sam3_health": True,
        "call_names": names,
        "attempts": reply.attempts,
        "usage": reply.usage,
        "request_ms": round(1000 * reply.seconds, 3),
        "executed_tools": 0,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fast-root", type=Path, default=probe.fast_root())
    parser.add_argument("--image", type=Path, action="append", required=True)
    parser.add_argument("--model", default="fast-rua-27b-real")
    parser.add_argument("--gateway-port", type=int, default=48710)
    parser.add_argument("--sam3-port", type=int, default=18300)
    parser.add_argument("--max-tokens", type=int, default=512)
    parser.add_argument(
        "--prompt",
        default="In one python tool call, print robot.state() and a short "
        "description of the object on the table. No motion.",
    )
    print(json.dumps(run(parser.parse_args()), indent=2))
