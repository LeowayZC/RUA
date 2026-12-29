"""Check that both clients can read the same reset. No model calls."""

import os
from pathlib import Path
import tempfile
import numpy as np
from rt_fast import Atomic
from rt_spar import upstream
from world import TASKS


def probe():
    folder = Path(os.environ["RT_PRESETS"])
    with tempfile.TemporaryDirectory() as cache:
        os.environ["TRACE"] = str(Path(cache) / "empty.json")
        sim = Atomic(cache)
        for skill, task in TASKS.items():
            for v in range(3):
                os.environ["VARIANT"] = str(v)
                for label in (folder / f"{skill}{v}.list").read_text().splitlines():
                    seed = int(label.split("_")[-1])
                    try:
                        sim.open(task, seed)
                        assert not sim.over and sim.proprio()
                        images = sim.observe(depth=False)["images"]
                        t = sim.env
                        obs = t.get_obs()["observation"]
                        state = upstream.robotwin_quantities_of_env(t)
                        assert {"left_arm", "right_arm"} <= state.keys()
                        for a, b in zip(
                            ("head", "left_wrist", "right_wrist"),
                            ("head_camera", "left_camera", "right_camera"),
                        ):
                            x, y = images[a], obs[b]["rgb"]
                            assert (
                                x.shape == y.shape and x.ndim == 3 and x.shape[2] == 3
                            )
                            assert np.ptp(x) > 0 and np.ptp(y) > 0
                        print("VIEWS", label, x.shape, sim.ep.case_id, flush=True)
                    finally:
                        sim.close(False)


if __name__ == "__main__":
    probe()
