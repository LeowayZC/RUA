"""Run Fast-RUA's stock single-episode entrypoint with a local timing relay."""

import argparse, json, os, subprocess, sys, threading, time, traceback, urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from paired import registry, request, key, save


def fixture(payload, n):
    command = dict(
        name="python",
        arguments=json.dumps(
            {
                "code": "print(len(robot.find('agentview', 'orange juice')))\nrobot.look('wrist')\nrobot.wait(3)"
            }
        ),
    )
    choice = dict(
        index=0,
        message=dict(
            role="assistant",
            content=None,
            tool_calls=[dict(type="function", id=f"call_{n}", function=command)],
        ),
        finish_reason="tool_calls",
    )
    return json.dumps(
        dict(
            id=f"test{n}",
            model=payload["model"],
            choices=[choice],
            usage=dict(prompt_tokens=10, completion_tokens=10, total_tokens=20),
        )
    ).encode()


def run(r, args, dev):
    folder = args.output / key(r)
    folder.mkdir(parents=True, exist_ok=False)
    save(Path("active.json"), dict(out=str(folder), r=r))
    calls = []
    errors = []

    class Relay(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            try:
                if self.path != "/v1/chat/completions":
                    return self.send_error(404)
                req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                assert req["model"] == args.model and not req.get("stream")
                req.update(
                    temperature=0.0,
                    top_p=1.0,
                    seed=0,
                    chat_template_kwargs=dict(enable_thinking=False),
                )
                step = json.loads((folder / "state.json").read_text())["steps"]
                if args.fixture:
                    data = fixture(req, len(calls))
                    stat = dict(step=step, fixture=True)
                else:
                    data, stat = request(
                        args.port, json.dumps(req, separators=(",", ":")).encode(), step
                    )
                calls.append(stat)
                save(folder / "requests.json", calls)
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except Exception:
                errors.append(traceback.format_exc())
                print(errors[-1], flush=True)
                self.send_error(502)

    with HTTPServer(("127.0.0.1", 0), Relay) as srv:
        thread = threading.Thread(target=srv.serve_forever, daemon=True)
        thread.start()
        env = os.environ.copy()
        for k in list(env):
            if any(
                kw in k.upper()
                for kw in (
                    "TOKEN",
                    "SECRET",
                    "KEY",
                    "PASSWORD",
                    "PROXY",
                    "CREDENTIAL",
                    "COOKIE",
                )
            ):
                env.pop(k)
        env.update(
            OPENAI_API_KEY="unused",
            API_BASE=f"http://127.0.0.1:{srv.server_port}/v1",
            MODEL=args.model,
            MODEL_PATH="",
            RUA_HARNESS_API_KEY_FILE="",
            RUA_HARNESS_API_PROXY="",
            MODE="single",
            TASK="libero_atomic_t" + str(r["variant"]),
            SEED=str(r["index"]),
            EGL="0",
            PROFILE="libero",
            RUA_HARNESS_PYTHON=sys.executable,
            RUA_HARNESS_LIBERO_PYTHON=sys.executable,
            OUT_DIR=str(folder / "episode"),
            RUA_HARNESS_RESULT_DIR=str(folder / "episode"),
            PYTHONNOUSERSITE="1",
            MAX_TURNS="2" if args.fixture else "1" if dev else "60",
        )
        print(time.ctime(), "START", args.model, key(r), flush=True)
        try:
            with (folder / "run.log").open("w") as log:
                rc = subprocess.call(
                    [
                        "bash",
                        "examples/eval/eval_libero.sh",
                        "--sim-socket",
                        os.environ["SOCKET"],
                    ],
                    cwd=os.environ["FAST"],
                    env=env,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                )
        finally:
            srv.shutdown()
            thread.join()
    if rc or errors or not calls:
        raise RuntimeError((folder, rc, len(calls), errors))
    (result,) = folder.glob("episode/**/result.json")
    y = json.loads(result.read_text())
    tr = json.loads((folder / "trace.json").read_text())
    assert (
        tr["instruction"] == y["instruction"]
        and y["step"] == tr["steps"]
        and bool(y["success"]) == tr["success"]
    )
    if any("perception unavailable" in str(e).lower() for e in y.get("errors", [])):
        raise RuntimeError(y["errors"])
    assert not y.get("error") and y["end"] not in [
        "error",
        "api_error",
        "server_error",
        "planner_error",
    ], y["end"]
    events = [
        json.loads(x) for x in (result.parent / "events.jsonl").read_text().splitlines()
    ]
    requests = [x for x in events if x["kind"] == "request"]
    assert len(requests) == len(calls) and all(x["status"] == 200 for x in requests)
    for j, row in enumerate(tr["rows"]):
        row["turn"] = sum(1 for c in calls if c["step"] <= j)
    reason = (
        "success" if tr["success"] else "budget" if tr["steps"] == 300 else y["end"]
    )
    tr.update(calls=calls, model=args.model, reason=reason)
    save(folder.with_suffix(".json"), tr)
    print("END", key(r), reason, len(calls), flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("model")
    p.add_argument("port", type=int)
    p.add_argument("output", type=Path)
    p.add_argument("--fixture", action="store_true")
    a = p.parse_args()
    a.output = a.output.resolve()
    rows = registry("manifest.json")
    if not a.fixture:
        with urllib.request.urlopen(f"http://127.0.0.1:{a.port}/v1/models") as f:
            assert json.load(f)["data"][0]["id"] == a.model
        with urllib.request.urlopen(os.environ["SAM3_URL"] + "/health") as f:
            assert json.load(f)["ok"]
    for k in range(1 if a.fixture else 3):
        r = {x: rows[0][x] for x in ("skill", "variant", "scene")}
        r["index"] = k
        if not (a.output / (key(r) + ".json")).exists():
            run(r, a, True)
    if a.fixture:
        return
    for r in rows:
        if (a.output / "STOP").exists():
            break
        if not (a.output / (key(r) + ".json")).exists():
            run(r, a, False)


if __name__ == "__main__":
    main()
