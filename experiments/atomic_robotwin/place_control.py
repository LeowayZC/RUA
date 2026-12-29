"""Privileged fixed-plan Place control. No state or geometry is given to a policy."""

import gc
import os
from pathlib import Path
import numpy as np
from grip_probe import Link, Driver, rig_for, rt_fast, TASKS, Recorded, write, read


def test(folder, key, preserve, film):
    _, v, seed = key.split("_")
    case = folder / ("command" if preserve else "reading") / key
    case.mkdir(exist_ok=True, parents=True)
    os.environ.update(
        TRACE=str(case / "trace.json"),
        VARIANT=v,
        CHECKPOINT="Control / " + case.parent.name,
    )
    sim = rt_fast.Atomic()
    cls = rt_fast.Episode
    if film:
        rt_fast.Episode = Recorded
    facts = sim.open(TASKS["Place"], int(seed))
    try:
        t = sim.env
        side = t.side
        log = []
        link = Link(sim, facts)
        d = Driver(link, link.state(), rig=rig_for(facts["task"], 0.74), log=log.append)
        if preserve:
            d.grip_goal[side] = sim.proprio()[side]["grip_command"]
        delta = np.array(t.coaster.get_functional_point(0)[:3]) - np.array(
            t.cup.get_functional_point(0)[:3]
        )
        target = d.grasp_pose(side)[:3, 3] + delta
        target[2] += 0.013
        approach = target.copy()
        approach[2] = d.grasp_pose(side)[2, 3]
        for point in (approach, target):
            move = d.goto(side, tuple(point))
            print("MOVE", str(move)[:220], flush=True)
            if not move.reached:
                break
        else:
            d.gripper(side, "open")
            if not sim.over:
                d.wait(4)
        r = sim.ep.rows
        result = dict(
            case=sim.ep.case_id,
            first=sim.ep.judge.first,
            steps=len(r),
            target=target.tolist(),
            last=r[-1] if r else None,
            events=log,
        )
        write(case / "stats.json", result)
        print(
            "CONTROL",
            key,
            preserve,
            result["first"],
            result["steps"],
            str(result["last"])[:420],
            flush=True,
        )
    finally:
        if film:
            sim.close()
        else:
            t.close_env()
        rt_fast.Episode = cls


if __name__ == "__main__":
    import sys

    folder = Path(os.environ["RUN_ROOT"]) / sys.argv[1]
    for key in read(Path(os.environ["RT_PRESETS"]) / "cases.json"):
        if key.startswith("Place_") and (not sys.argv[2:] or key in sys.argv[2:]):
            for p in (True, False):
                test(folder, key, p, key == "Place_0_100000")
                gc.collect()
