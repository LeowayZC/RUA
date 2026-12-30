"""Reject contradictory score evidence, re-run controls, check reset and idle states."""

import gc, json, os, sys
from pathlib import Path
from unlimited270 import remove_deadline

remove_deadline()
from atomic_score import Judge
from capture270 import retain_planners
from easy_grid import qualify
from link import Episode

if os.getenv("RUA_TOOLS5") == "1":
    from tools_score import PROFILES
else:
    from easy_score import PROFILES


def check(out, key):
    item = json.loads((out / (key + ".json")).read_text())
    s, v, seed = item["skill"], item["variant"], item["seed"]
    truth = Judge(s, item["initial"])
    wrong = Judge(s, item["initial"])
    inert = Judge(s, item["initial"])
    for row in item["rows"]:
        truth.step(row)
        changes = {
            "Pour": dict(mouth=[]),
            "Fill": dict(under=False),
            "Scoop": dict(kept=[]),
            "Dip": dict(inside=False),
            "Scan": dict(decoded=None),
            "Push": dict(pinch=True),
            "Pull": dict(pinch=False),
            "Rotate": dict(yaw=2 * item["initial"].get("yaw", 0) - row.get("yaw", 0)),
            "Shake": dict(hold=False),
        }
        wrong.step(dict(row, **changes[s]))
        inert.step(item["initial"])
    assert truth.first == item["first"] > 0 and not wrong.first and not inert.first
    for _ in range(2):
        ep = Episode(s, seed, v)
        try:
            assert ep.case_id == item["case_id"]
            for _ in range(250):
                ep.t.scene.step()
            assert not ep.judge.first and not ep.judge.broken
            if s != "Push":
                assert ep.judge.previous["hold"]
        finally:
            ep.t.close_env()
            del ep
            gc.collect()
    assert qualify(s, v, seed, out.parent / "replay")
    print("CHECKED", key, flush=True)
    return item["case_id"]


def main():
    out = Path(os.environ["W"]) / "grid"
    os.environ["RT_PRESETS"] = str(out)
    (out.parent / "replay").mkdir(exist_ok=True)
    retain_planners()
    for s in sys.argv[1:]:
        assert s in PROFILES
        cases = {}
        for v in range(3):
            keys = (out / f"{s}{v}.list").read_text().splitlines()
            assert len(keys) == 3 and all(k.startswith(f"{s}_{v}_") for k in keys)
            for key in keys:
                cases[key] = check(out, key)
        assert len(set(cases.values())) == 9
        (out / (s + ".verified")).write_text(json.dumps(cases, indent=2))


if __name__ == "__main__":
    main()
