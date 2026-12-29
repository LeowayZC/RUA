"""Compare actual physical prefixes and tool diagnostics. No model code is executed."""

from pathlib import Path
from collections import Counter
import json
import sys
from statistics import median
from queue270 import read, write
from budget_probe import KEYS, set_limit
from atomic_score import Judge, HZ
from audit270 import decode


def first(rows, key, flag=True):
    return next((i for i, r in enumerate(rows, 1) if r[key] == flag), None)


def extract(parent, compare=None, binary=None):
    row = read(parent / "result.json")
    folder = parent / row["attempt"]
    (native,) = list((folder / "native").glob("*/events.jsonl"))
    events = list(map(json.loads, native.read_text().splitlines()))
    cells = list(
        map(json.loads, native.with_name("cells.jsonl").read_text().splitlines())
    )
    trace = read(folder / "trace.json")
    rows = trace["rows"]
    assert row["case_id"] == trace["case_id"] and row["steps"] == len(rows)
    judge = Judge(trace["skill"], trace["initial"])
    for r in rows:
        judge.step(r)
    assert trace["first"] == row["first"] == judge.first
    goto = [e for e in events if e["kind"] == "goto" and not e.get("dry_run")]
    measurements = [e for e in events if e["kind"] == "measure"]
    sam = [e for e in events if e["kind"] == "sam3"]
    d = {
        k: row[k]
        for k in (
            "key",
            "case_id",
            "steps",
            "actions",
            "turns",
            "success",
            "first",
            "end",
        )
    }
    prefix = rows[: HZ * 30]
    d.update(
        skill=trace["skill"],
        model=parent.parent.name,
        contacts=first(rows, "contact"),
        lost=first(rows, "hold", False),
        table=first(rows, "table"),
        touch_both=first(rows, "hold"),
        receiver=first(rows, "other"),
        hit=first(rows, "hit") if trace["skill"] == "Strike" else None,
        max_open=max([r.get("opening", 0) for r in rows], default=0),
        peak_lift=max([r["p"][2] - trace["initial"]["p"][2] for r in rows], default=0),
        any_hold_30=any(r["hold"] for r in prefix),
        measurements=len(measurements),
        missing=sum(not e["found"] for e in measurements),
        warnings=sum(bool(e.get("warning")) for e in measurements),
        masks=len(sam),
        mask_empty=sum(not e.get("found") for e in sam),
        refused=sum(
            e["kind"] == "goto_refused" and not e.get("dry_run", False) for e in events
        ),
        actual_go=len(goto),
        errors_mm=[e["err_mm"] for e in goto if e.get("err_mm") is not None],
        cell_error=sum(
            bool(c.get("error")) and not c["error"].startswith("EpisodeOver")
            for c in cells
        ),
        cut=any((c["error"] or "").startswith("EpisodeOver") for c in cells),
        tool_counts=dict(
            Counter(e["name"] for e in events if e["kind"] == "robot_call_timing")
        ),
    )
    if compare is not None:
        pre = read(compare / "result.json")
        orig = compare / pre["attempt"]
        old = read(orig / "trace.json")
        assert all(
            trace[k] == old[k]
            for k in ("start", "initial", "text", "case_id", "controls")
        )
        (previous,) = list((orig / "native").glob("*/cells.jsonl"))
        old_cells = list(map(json.loads, previous.read_text().splitlines()))
        n = 0
        for l, r in zip(old["rows"], rows):
            if l != r:
                break
            n += 1
        c = 0
        for l, r in zip(old_cells, cells):
            if l["code"] != r["code"]:
                break
            c += 1
        d.update(
            prefix_steps=n,
            common_cells=c,
            old_cells=len(old_cells),
            old_steps=len(old["rows"]),
        )
        commands = read(folder / "commands.json")
        assert len(commands) == d["actions"]
        d["duration"] = [x["stop"] - x["start"] for x in commands]
        assert sum(d["duration"]) == len(rows)
        if binary:
            decode(folder / "demo.mp4", len(rows) // 10 + 26, binary)
    return d


def gather(root, names):
    return [
        extract(p.parent)
        for name in names
        for p in sorted((root / name).glob("*/result.json"))
    ]


def stats(data, seconds=30):
    for skill in ["all", "Pick", "Place", "Open", "Press", "Handover", "Strike"]:
        a = [d for d in data if skill == "all" or d["skill"] == skill]
        if not a:
            continue
        z = lambda k: sum(d[k] for d in a)
        err = [v for d in a for v in d["errors_mm"]]
        print(
            skill,
            len(a),
            z("success"),
            "cap",
            sum(d["steps"] >= HZ * seconds and not d["success"] for d in a),
            "first sec table",
            sum(0 < (d["table"] or 0) <= 250 for d in a),
            "no contact",
            sum(not d["contacts"] for d in a),
            "secs/action",
            round(z("steps") / HZ / max(z("actions"), 1), 3),
            "refused",
            z("refused"),
            sum(d["refused"] > 0 for d in a),
            "goto",
            z("actual_go"),
            "mm",
            round(median(err), 2) if err else None,
            "measure missing",
            z("missing"),
            z("measurements"),
            "warning",
            z("warnings"),
            "cells",
            z("cell_error"),
            "cut",
            z("cut"),
            flush=True,
        )


def controls(root, binary=None):
    """Check all pairs against the immutable case IDs and the requested controls."""
    cases = read(root / "cases.json")
    summary = []
    for branch, skills in (
        ("wait", ("Place", "Handover", "Strike")),
        ("target", ("Place",)),
    ):
        for skill in skills:
            keys = [k for k in cases if k.startswith(skill + "_")]
            assert len(keys) == 9
            for key in keys:
                paths = [root / branch / g / key for g in ("reading", "command")]
                a, b = [read(p / "stats.json") for p in paths]
                assert a["case"] == b["case"] == cases[key]
                if branch == "wait":
                    assert a["steps"] == b["steps"] == HZ and a["side"] == b["side"]
                    assert a["opening"] == b["opening"] and a["target"] == b["target"]
                    i = 6 if a["side"] == "left" else 13
                    assert len(a["commands"]) == len(b["commands"]) == 5
                    for x, y in zip(a["commands"], b["commands"]):
                        assert x[:i] + x[i + 1 :] == y[:i] + y[i + 1 :]
                        assert (
                            abs(x[i] - a["opening"]) < 1e-6
                            and abs(y[i] - b["target"]) < 1e-6
                        )
                    result = [r["continuous"] for r in (a, b)]
                else:
                    assert a["target"] == b["target"]
                    moves = [
                        [
                            e["target"]
                            for e in r["events"]
                            if e["kind"] == "goto" and not e.get("dry_run")
                        ]
                        for r in (a, b)
                    ]
                    assert moves[0] == moves[1] and len(moves[0]) == 2
                    result = [0 < r["first"] <= 30 * HZ for r in (a, b)]
                if binary and key.endswith("_0_100000"):
                    for path, r in zip(paths, (a, b)):
                        decode(path / "demo.mp4", r["steps"] // 10 + 26, binary)
                summary.append(
                    dict(branch=branch, key=key, reading=result[0], command=result[1])
                )
    return summary


if __name__ == "__main__":
    base, run = map(Path, sys.argv[1:3])
    if len(sys.argv) == 3:
        data = gather(base, ["f9", "f27"])
        assert len(data) == 108
        write(run / "baseline.json", data)
        stats(data)
    else:
        set_limit(120)
        for label, folder, reference, keys in [
            ("long", run, base, KEYS),
            ("restored", run / "restored", run, KEYS[1:2] + KEYS[3:]),
        ]:
            data = []
            for name in ("f9", "f27"):
                for k in keys:
                    d = extract(folder / name / k, reference / name / k, sys.argv[3])
                    print(
                        label,
                        name,
                        k,
                        d["first"],
                        d["prefix_steps"],
                        d["common_cells"],
                        d["old_cells"],
                        flush=True,
                    )
                    data.append(d)
            write(run / (label + ".json"), data)
            stats(data, 120)
