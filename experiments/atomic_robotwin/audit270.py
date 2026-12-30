"""Check pairing, physical scores, request timing and every frame. Safe while running."""

import argparse, hashlib, json, subprocess
from pathlib import Path
from queue270 import MODELS, TASKS, read, write, check_trace


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def decode(path, expected, binary):
    proc = subprocess.run(
        [
            binary,
            "-hide_banner",
            "-v",
            "error",
            "-xerror",
            "-threads",
            "2",
            "-i",
            str(path),
            "-map",
            "0:v:0",
            "-fps_mode",
            "passthrough",
            "-progress",
            "pipe:1",
            "-f",
            "null",
            "-",
        ],
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    meta = dict(x.split("=", 1) for x in proc.stdout.splitlines() if "=" in x)
    if (
        int(meta["frame"]) != expected
        or abs(int(meta["out_time_us"]) - expected * 40000) > 41000
    ):
        raise ValueError((path, meta, expected))


def validate(root, name, key, identity, binary, full=False):
    p = root / name / key / "result.json"
    row = read(p)
    assert (
        row["model"] == MODELS[name]
        and row["key"] == key
        and row["case_id"] == identity
    )
    assert row["turns"] == len(row["ms"]) and min(row["ms"]) > 0
    path = p.parent / row["attempt"]
    movie = path / "demo.mp4"
    cache = path / "verified.json"
    if (
        not full
        and cache.exists()
        and read(cache)["result"] == sha(p)
        and movie.stat().st_size == read(cache)["size"]
    ):
        return
    for k, v in check_trace(path, key, identity).items():
        assert row[k] == v, k
    if name.startswith("f"):
        (events,) = (path / "native").glob("*/events.jsonl")
        req = [
            x
            for x in map(json.loads, events.read_text().splitlines())
            if x["kind"] == "request"
        ]
        assert all(x["status"] == 200 for x in req)
        assert [round(x["seconds"] * 1000, 4) for x in req] == row["ms"]
        result = read(events.with_name("result.json"))
        assert (
            result["success"] == row["success"]
            and result["settings"]["max_turns"] == 40
        )
        assert (
            result["instruction"] == row["text"]
            and result["settings"]["model"] == MODELS[name]
        )
        assert result["turns"] == row["turns"] <= 40
    else:
        wire = read(path / "wire.json")
        assert [(r["end"] - r["start"]) / 1e6 for r in wire] == row["ms"]
        assert row["turns"] <= 45
        calls = read(path / "calls.json")
        assert len(calls) + int(row["end"] == "invalid_action") == row["turns"]
        assert all(
            r["step"] == c["before"] and c["after"] >= c["before"]
            for r, c in zip(wire, calls)
        )
    decode(movie, row["frames"], binary)
    stamp = dict(
        result=sha(p),
        video=sha(movie),
        trace=sha(path / "trace.json"),
        size=movie.stat().st_size,
    )
    if cache.exists() and read(cache) != stamp:
        raise ValueError("file changed: " + str(path))
    write(cache, stamp)
    print("VERIFIED", name, key, flush=True)


def collect(root, binary, full=False):
    cases = read(root / "cases.json")
    assert len(set(cases.values())) == len(cases) == len(TASKS) * 9
    assert all(sum(k.startswith(s + "_") for k in cases) == 9 for s in TASKS)
    pairs = {}
    rows = []
    for name in MODELS:
        for key, identity in cases.items():
            p = root / name / key / "result.json"
            if not p.exists():
                continue
            validate(root, name, key, identity, binary, full)
            row = read(p)
            pair = (row["text"], row["start"], row["case_id"])
            assert pairs.setdefault(key, pair) == pair
            rows.append(
                dict(
                    name=name,
                    video=f"{name}/{key}/{row['attempt']}/demo.mp4",
                    **{
                        k: row[k]
                        for k in (
                            "key",
                            "text",
                            "case_id",
                            "success",
                            "first",
                            "steps",
                            "actions",
                            "ms",
                            "turns",
                            "end",
                            "wall_s",
                        )
                    },
                )
            )
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--ffmpeg", default="ffmpeg")
    p.add_argument("--full", action="store_true")
    a = p.parse_args()
    rows = collect(a.root, a.ffmpeg, a.full)
    write(a.root / "metrics.json", rows)
    print("AUDITED", len(rows))
    if a.full and len(rows) != len(TASKS) * 9 * len(MODELS):
        raise RuntimeError("incomplete")
