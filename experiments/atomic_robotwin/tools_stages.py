"""Post hoc task milestones. Count each trial once, before loss of the grip."""

import json
from pathlib import Path
import sys
from atomic_score import Judge
from unlimited270 import remove_deadline
from tools_score import PROFILES


STAGES = {
    "Pour": ("触发倾转", "至少一颗入筐"),
    "Scan": ("读头对准", "正确解码一次"),
    "Fill": ("进入出料区", "杯内至少一颗"),
    "Scoop": ("贴桌装入一颗", "抬高并保留一颗"),
    "Dip": ("端点进入杯口投影", "进入杯内且达到目标深度"),
}


def stages(data):
    skill = data["skill"]
    j = Judge(skill, data["initial"])
    a = b = False
    for r in data["rows"]:
        j.step(r)
        if j.broken:
            break
        if not r["hold"]:
            continue
        if skill == "Pour":
            a |= j.event
            b |= a and bool(set(r["received"]) & getattr(j, "gate", set()))
        elif skill == "Scan":
            a |= r["aligned"]
            b |= r["aligned"] and r["decoded"] == j.initial["target"]
        elif skill == "Fill":
            a |= r["under"]
            b |= a and bool(r["kept"])
        elif skill == "Scoop":
            loaded = getattr(j, "loaded", set())
            a |= bool(loaded)
            b |= r["clearance"] >= 0.03 and bool(loaded & set(r["kept"]))
        elif skill == "Dip":
            a |= r["inside"]
            b |= r["inside"] and r["required"] <= r["depth"] <= 0.068
        if j.first:
            break
    assert j.first == data["first"]
    return [a, b, bool(j.first), j.broken]


def summarize(root):
    rows = json.loads((root / "metrics.json").read_text())
    seen = set()
    counts = {s: {} for s in PROFILES}
    for row in rows:
        path = (root / row["video"]).with_name("trace.json").resolve()
        assert path.is_relative_to(root.resolve())
        data = json.loads(path.read_text())
        assert data["case_id"] == row["case_id"]
        pair = (row["name"], row["case_id"])
        assert pair not in seen
        seen.add(pair)
        a, b, ok, broken = stages(data)
        assert ok == row["success"] and ok <= b <= a
        group = counts[data["skill"]].setdefault(row["name"], [0] * 7)
        for i, n in enumerate(
            [1, a, b, ok, broken, not broken and not a, not broken and a and not ok]
        ):
            group[i] += int(n)
    return counts


if __name__ == "__main__":
    remove_deadline()
    print(json.dumps(summarize(Path(sys.argv[1]))))
