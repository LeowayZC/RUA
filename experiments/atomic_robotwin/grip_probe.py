"""Simulation-only: does an unmodified Fast wait preserve a scripted pre-grasp?"""

import gc
import os
from pathlib import Path
import numpy as np
import rt_fast
from rua_harness.motion.driver import Driver
from rua_harness.benches.robotwin.host import snapshot
from rua_harness.benches.robotwin.rig import rig_for
from world import TASKS
from queue270 import read, write
from capture270 import Recorded


class Link:
    def __init__(self, sim, facts):
        self.sim = sim
        self.facts = facts
        self.commands = []

    def state(self):
        return snapshot(
            self.sim.proprio(), seq=self.sim.step, step=self.sim.step, facts=self.facts
        )

    def act(self, action):
        q = np.concatenate(
            [
                np.r_[action[a + "_arm_joint_state"], action[a + "_ee_joint_state"]]
                for a in ("left", "right")
            ]
        )
        self.commands.append(q.tolist())
        self.sim.act(q)
        return self.state()


def trial(root, key, preserve):
    skill, v, seed = key.split("_")
    out = root / ("command" if preserve else "reading") / key
    out.mkdir(parents=True, exist_ok=True)
    movie = key.endswith("_0_100000")
    original = rt_fast.Episode
    if movie:
        rt_fast.Episode = Recorded
    os.environ.update(
        TRACE=str(out / "trace.json"), VARIANT=v, CHECKPOINT="Wait / " + out.parent.name
    )
    sim = rt_fast.Atomic()
    try:
        facts = sim.open(TASKS[skill], int(seed))
        ep = sim.ep
        side = ep.t.side
        arm = sim.proprio()[side]
        link = Link(sim, facts)
        driver = Driver(link, link.state(), rig=rig_for(facts["task"], 0.74))
        detected = driver.holding(side)
        if preserve:
            driver.grip_goal[side] = arm["grip_command"]
        driver.wait(5)
        rows = ep.rows
        assert len(rows) >= 250
        first = rows[:250]
        info = dict(
            key=key,
            case=ep.case_id,
            side=side,
            opening=arm["gripper"],
            target=arm["grip_command"],
            detected=detected,
            steps=len(rows),
            commands=link.commands,
            held=first[-1]["hold"],
            fell=any(r["table"] for r in first),
            continuous=all(r["hold"] for r in first),
            drop_mm=1000 * (ep.initial["p"][2] - first[-1]["p"][2]),
        )
        if movie:
            sim.close(False)
        else:
            ep.t.close_env()
        write(out / "stats.json", info)
        print(
            "WAIT",
            key,
            preserve,
            info["steps"],
            info["held"],
            info["fell"],
            info["drop_mm"],
            flush=True,
        )
        return info
    finally:
        rt_fast.Episode = original


if __name__ == "__main__":
    root = Path(os.environ["RUN_ROOT"]) / "wait"
    for key in read(Path(os.environ["RT_PRESETS"]) / "cases.json"):
        if key.split("_")[0] not in ("Place", "Strike", "Handover"):
            continue
        a, b = [trial(root, key, p) for p in (False, True)]
        assert a["case"] == b["case"]
        i = 6 if a["side"] == "left" else 13
        for x, y in zip(a["commands"], b["commands"]):
            assert x[:i] + x[i + 1 :] == y[:i] + y[i + 1 :]
        gc.collect()
