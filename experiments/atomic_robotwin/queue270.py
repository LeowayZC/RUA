"""Sequential per-model execution. Each attempt is immutable; keep rejected runs separately."""

import gc
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.request

import atomic_score
from atomic_score import Judge

MODELS = {
    "f9": "Fast-RUA-9B-SFT",
    "f27": "Fast-RUA-27B-SFT",
    "rl": "SPAR-9B-RL-LIBERO-Fast",
    "cos": "SPAR-9B-CoSFT",
    "cpt": "SPAR-9B-CPT",
}
TASKS = dict(
    Pick="pick_dual_bottles",
    Place="place_empty_cup",
    Open="open_microwave",
    Press="click_bell",
    Handover="handover_block",
    Strike="beat_block_hammer",
)


if os.getenv("RUA_TOOLS5") == "1":
    from tools_score import PROFILES as TASKS
elif os.getenv("RUA_EASY4") == "1":
    from easy_score import PROFILES as TASKS


def read(p):
    return json.loads(p.read_text())


def write(p, data):
    tmp = p.with_suffix(".part")
    tmp.write_text(json.dumps(data, ensure_ascii=False))
    tmp.replace(p)


def check_trace(path, key, identity):
    data = read(path / "trace.json")
    assert (
        data["case_id"] == identity
        and key == f"{data['skill']}_{data['variant']}_{data['seed']}"
    )
    ref = read(Path(os.environ["RT_PRESETS"]) / (key + ".json"))
    for k in ("start", "text", "initial", "controls"):
        assert data[k] == ref[k], k
    judge = Judge(data["skill"], data["initial"])
    for row in data["rows"]:
        judge.step(row)
    assert judge.first == data["first"]
    clock = read(path / "clock.json")
    assert [p[0] for p in clock] == list(range(0, len(data["rows"]) + 1, 10)) + [
        len(data["rows"])
    ]
    assert (path / "demo.mp4").stat().st_size > 1000
    return dict(
        key=key,
        case_id=identity,
        text=data["text"],
        start=data["start"],
        success=bool(judge.first),
        first=judge.first,
        steps=len(data["rows"]),
        actions=data["actions"],
        frames=len(clock) + 24,
    )


def fast(root, path, model, port, key):
    skill, v, seed = key.split("_")
    write(
        root / "current.json",
        dict(variant=int(v), trace=str(path / "trace.json"), model=model),
    )
    with (path / "agent.log").open("w") as log:
        rc = subprocess.call(
            [
                "bash",
                "fast.sh",
                model,
                str(port),
                str(path.relative_to(root) / "native"),
                TASKS[skill],
                seed,
            ],
            cwd=root,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
    (result,) = list((path / "native").glob("*/result.json"))
    r = read(result)
    events = [
        json.loads(s) for s in result.with_name("events.jsonl").read_text().splitlines()
    ]
    req = [e for e in events if e["kind"] == "request"]
    assert (
        r["task"] == TASKS[skill]
        and int(r["seed"]) == int(seed)
        and r["settings"]["model"] == model
    )
    assert req and all(x["status"] == 200 for x in req), (rc, r["end"], r["errors"])
    assert r["turns"] == len(req), (r["turns"], len(req))
    return dict(
        ms=[round(x["seconds"] * 1000, 4) for x in req],
        turns=r["turns"],
        end=r["end"],
        rc=rc,
        errors=r["errors"],
        native_success=r["success"],
        instruction=r["instruction"],
    )


def spar(path, model, port, key):
    import rt_spar

    skill, v, seed = key.split("_")
    os.environ.update(TRACE=str(path / "trace.json"), CHECKPOINT=model)
    end = "turn_limit"
    try:
        rt_spar.run(model, port, path, skill, int(seed), int(v), 45)
    except (ValueError, KeyError, TypeError, AttributeError, OverflowError) as e:
        from spar.inference.edge_engine import parse_and_validate_action

        raw = read(path / "wire.json")
        if len(raw) != len(read(path / "calls.json")) + 1:
            raise
        # Only a last response rejected by the frozen parser is a policy failure.
        from spar.inference.edge_engine import OpenAIVLLMActionClient

        client = OpenAIVLLMActionClient(
            base_url=f"http://127.0.0.1:{port}/v1",
            model_name=model,
            environment_prompt=rt_spar.upstream.ROBOTWIN_ENV_PROMPT,
            instruction=read(path / "trace.json")["text"],
            schema=rt_spar.upstream.DUAL_ARM_SCHEMA,
            prefill_json_header=True,
            enable_thinking=False,
        )
        try:
            parse_and_validate_action(
                client.det_prefix + (raw[-1]["choice"]["message"]["content"] or ""),
                client.schema,
            )
        except (ValueError, KeyError, TypeError, AttributeError, OverflowError):
            end = "invalid_action"
        else:
            raise e
    req = read(path / "wire.json")
    assert (
        len(req) == len(read(path / "calls.json")) + int(end == "invalid_action")
        and req
    )
    return dict(ms=[x["ms"] for x in req], turns=len(req), end=end)


def run(name, port):
    model = MODELS[name]
    root = Path(os.environ["RUN_ROOT"]).resolve()
    grid = Path(os.environ["RT_PRESETS"])
    cases = read(root / "cases.json")
    assert (
        cases == read(grid / "cases.json")
        and len(set(cases.values())) == len(cases) == len(TASKS) * 9
    )
    assert (
        hashlib.sha256((root / "cases.json").read_bytes()).hexdigest()
        == os.environ["CASE_SHA"]
    )
    assert (
        json.load(
            urllib.request.urlopen(f"http://127.0.0.1:{port}/v1/models", timeout=10)
        )["data"][0]["id"]
        == model
    )
    isfast = name.startswith("f")
    if not isfast:
        import capture270, rt_spar

        capture270.retain_planners()
        capture270.metering(port)
        rt_spar.Episode = capture270.Recorded
    groups = [[k for k in cases if k.startswith(s + "_")] for s in TASKS]
    assert all(len(a) == 9 for a in groups)
    for block in zip(*groups):
        for key in block:
            parent = root / name / key
            if (parent / "result.json").exists():
                continue
            parent.mkdir(parents=True, exist_ok=True)
            path = parent / str(time.time_ns())
            print("BEGIN", time.ctime(), name, key, path.name, flush=True)
            t = time.time()
            if isfast:
                path.mkdir()
                fields = fast(root, path, model, port, key)
            else:
                fields = spar(path, model, port, key)
            stats = check_trace(path, key, cases[key])
            if isfast:
                assert (
                    fields["native_success"] == stats["success"]
                    and fields["instruction"] == stats["text"]
                )
            elif stats["success"]:
                fields["end"] = "success"
            elif stats["steps"] >= atomic_score.LIMIT:
                fields["end"] = "sim_limit"
            assert all(x > 0 for x in fields["ms"])
            item = dict(
                **stats,
                **fields,
                model=model,
                attempt=path.name,
                wall_s=time.time() - t,
            )
            write(parent / "result.json", item)
            print(
                "DONE",
                time.ctime(),
                name,
                key,
                item["success"],
                item["turns"],
                round(item["wall_s"], 2),
                item["end"],
                flush=True,
            )
            gc.collect()
    print("ALL_DONE", name, flush=True)


if __name__ == "__main__":
    run(sys.argv[1], int(sys.argv[2]))
