"""Verify both native observation interfaces and the restored pre-grip command."""

import os, sys, tempfile, gc
from pathlib import Path
import numpy as np
from capture270 import retain_planners
from rt_fast import Atomic
from rt_spar import upstream
from restore_hold import restore

if os.getenv("RUA_TOOLS5") == "1":
    from tools_score import PROFILES
else:
    from easy_score import PROFILES
from grip_probe import Link
from rua_harness.motion.driver import Driver
from rua_harness.benches.robotwin.rig import rig_for


def check(root, labels, cache):
    os.environ.update(RT_PRESETS=str(root), TRACE=str(Path(cache) / "empty.json"))
    sim = Atomic(cache)
    for label in labels:
        skill, variant, seed = label.split("_")
        os.environ["VARIANT"] = variant
        try:
            facts = sim.open(PROFILES[skill], int(seed))
            t = sim.env
            assert not sim.over
            start = sim.proprio()
            images = sim.observe(depth=False)["images"]
            obs = t.get_obs()["observation"]
            assert {"left_arm", "right_arm"} <= upstream.robotwin_quantities_of_env(
                t
            ).keys()
            for a, b in zip(
                ("head", "left_wrist", "right_wrist"),
                ("head_camera", "left_camera", "right_camera"),
            ):
                x, y = images[a], obs[b]["rgb"]
                assert (
                    x.shape == y.shape
                    and x.shape[2] == 3
                    and np.ptp(x) > 0
                    and np.ptp(y) > 0
                )
            if skill != "Push":
                link = Link(sim, facts)
                driver = Driver(link, link.state(), rig=rig_for(facts["task"], 0.74))
                print(
                    "PRELOAD",
                    label,
                    start[t.side]["gripper"],
                    start[t.side]["grip_command"],
                    flush=True,
                )
                assert t.side in restore(driver, ("left", "right"), start)
                driver.wait(5)
                assert (
                    sim.ep.rows[-1]["hold"]
                    and not sim.ep.judge.first
                    and not sim.ep.judge.broken
                )
            print("VIEWS", label, sim.ep.case_id, flush=True)
        finally:
            sim.close(False)
            gc.collect()


if __name__ == "__main__":
    retain_planners()
    root = Path(os.environ["W"]) / "grid"
    with tempfile.TemporaryDirectory() as cache:
        check(root, sys.argv[1:], cache)
