"""Prepare synchronized annotated playback from the verified, unrestricted RoboTwin batch."""

import bisect
import hashlib
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

from atomic_score import HZ, Judge

FPS = 25
ORDER = ("f27", "f9", "rl", "cos", "cpt")
NAMES = (
    "Fast-RUA 27B SFT",
    "Fast-RUA 9B SFT",
    "SPAR RL-Fast",
    "SPAR CoSFT",
    "SPAR CPT",
)
CASES = {
    "Pick_0_100000": ("抓起左侧瓶子", "双指夹持 · 离桌抬升至少 50 mm"),
    "Place_0_100001": ("将杯子放到杯垫上", "松爪后放稳 · 中心偏差不超过 25 mm"),
    "Open_1_100005": ("打开微波炉门", "门开度至少 70% · 机身位移不超过 10 mm"),
    "Press_1_100001": ("按下红色按钮", "按下至少 80% · 松开并回弹"),
    "Handover_0_100002": ("左手将方块交给右手", "双手先共同夹持 · 方块不得触桌"),
    "Strike_2_100002": ("用锤头敲击红色方块", "保持夹持 · 有效撞击后抬起锤头"),
}


TOOLS5 = {
    "Pour_2_100000": ("将红杯里的球倒进蓝筐", "至少 4 颗入筐 · 其余留杯 · 不外洒"),
    "Scan_0_100002": ("扫描桌上的二维码", "距离 10–16 cm · 对准并读对至少 8 次"),
    "Fill_1_100002": ("将红杯移至喷口下接取", "杯子保持正立 · 完整接住 8 颗球"),
    "Scoop_1_100000": ("用红勺舀起黄色球", "贴桌装入 · 抬高 30 mm 并保留至少 2 颗"),
    "Dip_2_100002": ("将探头浸入杯中", "端点位于杯内 · 低于蓝色平面 30–68 mm"),
}
if os.getenv("RUA_TOOLS5") == "1":
    CASES = TOOLS5


def read(p):
    return json.loads(p.read_text())


def lines(p):
    return list(map(json.loads, p.read_text().splitlines()))


def request_gaps(ts, requests, base):
    """Intersect all feasible clock offsets, rejecting ambiguous frame assignments."""
    candidates = [(base - 0.02, base + 1.1, ())]
    for q in requests:
        left, right = q["t"] - q["seconds"], q["t"]
        valid = []
        for low, high, indices in candidates:
            start = max(0, bisect.bisect_left(ts, low + right - 0.025) - 1)
            stop = min(len(ts) - 1, bisect.bisect_right(ts, high + left + 0.025))
            for i in range(start, stop):
                a = max(low, ts[i] - left - 0.025)
                b = min(high, ts[i + 1] - right + 0.025)
                if a <= b:
                    valid.append((a, b, indices + (i,)))
        if not valid:
            raise ValueError("inconsistent recording clock")
        candidates = valid
    if len(candidates) != 1:
        raise ValueError("ambiguous request alignment")
    return candidates[0][2]


def fast_calls(folder, r, clock):
    (event,) = (folder / "native").glob("*/events.jsonl")
    requests = [v for v in lines(event) if v["kind"] == "request"]
    cells = lines(event.with_name("cells.jsonl"))
    assert len(cells) == len(requests) == r["turns"]
    ts = [x[2] / 1e9 for x in clock]
    # The directory timestamp bounds the logger epoch to a second. All pauses
    # must fit the same epoch, within the resolution of the individual clocks.
    base = (
        datetime.strptime(event.parent.name.split("-")[-1], "%Y%m%dT%H%M%S")
        .replace(tzinfo=timezone(timedelta(hours=8)))
        .timestamp()
    )
    starts = [clock[i][0] for i in request_gaps(ts, requests, base)]
    for j, (q, c) in enumerate(zip(requests, cells)):
        assert (
            q["status"] == 200
            and abs(q["seconds"] * 1000 - r["ms"][j]) < 1e-6
            and c["turn"] == j + 1
        )
    out = []
    prev = 0
    for j, c in enumerate(cells):
        stop = starts[j + 1] if j + 1 < len(starts) else r["steps"]
        assert prev == c["step_before"] and (c["step_after"] == prev) == (
            stop == starts[j]
        )
        prev = c["step_after"]
        names = list(
            dict.fromkeys(
                x["name"] for x in c["calls"] if "dry_run=True" not in x["args"]
            )
        )
        out.append(dict(step=starts[j], tools=names))
    assert prev == r["actions"]
    return out


def spar_calls(folder, r):
    wire = read(folder / "wire.json")
    calls = read(folder / "calls.json")
    assert len(wire) == len(calls) == r["turns"]
    out = []
    for j, (w, c) in enumerate(zip(wire, calls)):
        assert w["step"] == c["before"] and (w["end"] - w["start"]) / 1e6 == r["ms"][j]
        assert c["after"] == (
            calls[j + 1]["before"] if j + 1 < len(calls) else r["steps"]
        )
        desc = []
        for side, label in (("left", "左"), ("right", "右")):
            if any(abs(v) >= 0.0001 for v in c["action"][side + "_arm"].values()):
                desc.append(label + "臂")
            grip = c["action"][side + "_gripper"]["width"]
            if abs(grip) > 0.3:
                desc.append(label + ("开爪" if grip > 0 else "闭爪"))
        out.append(dict(step=w["step"], tools=desc or ["保持"]))
    return out


def state(skill, x, initial, j):
    if skill in ("Pour", "Fill", "Scoop", "Scan", "Dip"):
        grip = "夹持中断" if j.broken else ("夹持" if x["hold"] else "未夹稳")
        if skill == "Pour":
            return f"{grip} · 杯内 {len(x['kept'])} · 入筐 {len(x['received'])}/5"
        if skill == "Fill":
            status = "已对准" if x["under"] else "未对准"
            return f"{grip} · {status} · 接住 {len(x['kept'])}/{x['dose']}"
        if skill == "Scan":
            status = "对准" if x["aligned"] else "偏离"
            return f"{grip} · {status} · 读对 {getattr(j, 'reads', 0)} 次"
        if skill == "Scoop":
            return (
                f"{grip} · {len(x['kept'])} 颗 · 离桌 {round(x['clearance'] * 1000)} mm"
            )
        status = "口内" if x["inside"] else "口外"
        return f"{grip} · {status} · 深度 {x['depth'] * 1000:+.0f} mm"
    if skill == "Pick":
        return (
            "双指夹持" if x["hold"] else "未夹稳"
        ) + f"  ·  抬升 {(x['p'][2] - initial['p'][2]) * 1000:.0f} mm"
    if skill == "Place":
        return (
            "杯垫支撑" if x["supported"] else "未落垫"
        ) + f"  ·  偏差 {x['error'] * 1000:.0f} mm"
    if skill == "Open":
        return (
            "接触中" if x["contact"] else "无接触"
        ) + f"  ·  门开度 {max(0, x['opening']):.0%}"
    if skill == "Press":
        return (
            "已按下" if j.event else "未按下"
        ) + f"  ·  行程 {max(0, x['travel']):.0%}"
    if skill == "Handover":
        if x["table"]:
            return "方块触桌"
        return ("左爪夹持" if x["hold"] else "左爪未夹持") + (
            "  ·  右爪夹持" if x["other"] else "  ·  右爪未夹持"
        )
    return (
        "已命中" if j.event else "未命中"
    ) + f"  ·  锤头高 {x['head'][2] * 100:.1f} cm"


def prepare(root, key):
    paired = None
    result = []
    for name in ORDER:
        path = root / name / key
        r = read(path / "result.json")
        folder = path / r["attempt"]
        seal = read(folder / "verified.json")
        for item, file in (
            ("video", folder / "demo.mp4"),
            ("trace", folder / "trace.json"),
            ("result", path / "result.json"),
        ):
            assert hashlib.sha256(file.read_bytes()).hexdigest() == seal[item]
        tr = read(folder / "trace.json")
        identity = [
            tr[k]
            for k in (
                "case_id",
                "start",
                "controls",
                "initial",
                "text",
                "variant",
                "seed",
            )
        ]
        if paired is None:
            paired = identity
        assert (
            paired == identity
            and r["case_id"] == tr["case_id"] == read(root / "cases.json")[key]
        )
        assert (
            r["steps"] == len(tr["rows"])
            and r["key"] == key
            and r["text"] == tr["text"]
        )
        clock = read(folder / "clock.json")
        assert [c[0] for c in clock] == list(range(0, r["steps"] + 1, 10)) + [
            r["steps"]
        ]
        assert all(x[2] < y[2] for x, y in zip(clock, clock[1:]))
        calls = (
            fast_calls(folder, r, clock)
            if name.startswith("f")
            else spar_calls(folder, r)
        )
        assert calls[0]["step"] == 0
        skill, init = tr["skill"], tr["initial"]
        judge = Judge(skill, init)
        states = [state(skill, init, init, judge)]
        for i, x in enumerate(tr["rows"], 1):
            judge.step(x)
            if i % 10 == 0:
                states.append(state(skill, x, init, judge))
        states.append(state(skill, tr["rows"][-1], init, judge))
        assert (
            len(states) == len(clock)
            and judge.first == tr["first"] == r["first"]
            and bool(judge.first) == r["success"]
        )
        item = {
            k: r[k]
            for k in (
                "case_id",
                "key",
                "text",
                "steps",
                "actions",
                "turns",
                "end",
                "first",
                "success",
                "ms",
            )
        }
        item.update(
            name=name,
            calls=calls,
            states=states,
            elapsed=sum(r["ms"]) / 1000 + r["steps"] / HZ,
        )
        result.append(item)
    return result


if __name__ == "__main__":
    import atomic_score

    atomic_score.LIMIT = float("inf")
    root, out = map(Path, sys.argv[1:3])
    out.mkdir(exist_ok=True, parents=True)
    for key in CASES:
        data = prepare(root, key)
        print(
            key,
            [(r["name"], r["turns"], round(r["elapsed"], 2)) for r in data],
            flush=True,
        )
        (out / (key + ".json")).write_text(json.dumps(data, ensure_ascii=False))
