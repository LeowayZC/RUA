"""Test one initialization change in a separate Fast-RUA simulator client process."""

import json
import os
import runpy
from pathlib import Path


def restore(driver, arms, start):
    changes = {}
    for arm in arms:
        target = float(start[arm]["grip_command"])
        if target <= 0.05 and 0.186 < driver.grip_goal[arm] < 0.97:
            changes[arm] = [driver.grip_goal[arm], target]
    if len(changes) != 1:
        raise ValueError("expected one preloaded gripper")
    for arm, (_, target) in changes.items():
        driver.grip_goal[arm] = target
    return changes


def main():
    from rua_harness.benches.robotwin.host import TwinHost

    init = TwinHost.__init__

    def probe(self, session, opened, *args, **kwargs):
        init(self, session, opened, *args, **kwargs)
        changed = restore(self.driver, self.rig.arms, opened["start"])
        Path(os.environ["OUT_DIR"]).mkdir(parents=True, exist_ok=True)
        (Path(os.environ["OUT_DIR"]) / "hold.json").write_text(json.dumps(changed))

    TwinHost.__init__ = probe
    runpy.run_module("rua_harness.benches.run", run_name="__main__")


if __name__ == "__main__":
    main()
