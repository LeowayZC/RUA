"""Controlled RoboTwin timeout diagnostic. Run in dedicated processes only."""

import os
from pathlib import Path
import sys
import time

import atomic_score
from queue270 import MODELS, read, write, fast, check_trace

KEYS = [s + "_0_100000" for s in ("Pick", "Place", "Open", "Handover", "Strike")]


def set_limit(seconds):
    atomic_score.LIMIT = atomic_score.HZ * seconds
    if "link" in sys.modules:
        sys.modules["link"].LIMIT = atomic_score.LIMIT


def server(root):
    import capture270
    import numpy as np

    capture270.retain_planners()

    class Instrumented(capture270.Recorded):
        def __init__(self, *a, **kw):
            super().__init__(*a, **kw)
            self.commands = []
            t = self.t
            act = t.take_action

            def observed(action, *args, **kwargs):
                start = len(self.rows)
                result = act(action, *args, **kwargs)
                self.commands.append(
                    dict(
                        start=start,
                        stop=len(self.rows),
                        target=np.asarray(action).tolist(),
                        state=[
                            np.asarray(
                                getattr(
                                    t.robot, "get_" + arm + "_arm_real_jointState"
                                )()
                            ).tolist()
                            for arm in ("left", "right")
                        ],
                    )
                )
                return result

            t.take_action = observed

        def save(self, path):
            write(path.with_name("commands.json"), self.commands)
            super().save(path)

    capture270.Recorded = Instrumented
    return capture270.fast(root)


def run(root, name, port):
    cases = read(root / "cases.json")
    assert cases == read(Path(os.environ["RT_PRESETS"]) / "cases.json")
    for key in KEYS:
        folder = root / name / key
        if (folder / "result.json").exists():
            continue
        folder.mkdir(exist_ok=True, parents=True)
        attempt = folder / str(time.time_ns())
        attempt.mkdir()
        print("BEGIN", name, key, time.ctime(), flush=True)
        fields = fast(root, attempt, MODELS[name], port, key)
        stats = check_trace(attempt, key, cases[key])
        assert (
            fields["native_success"] == stats["success"]
            and fields["instruction"] == stats["text"]
        )
        commands = read(attempt / "commands.json")
        assert len(commands) == stats["actions"]
        item = dict(**fields, **stats, attempt=attempt.name, model=MODELS[name])
        write(folder / "result.json", item)
        print(
            "DONE",
            name,
            key,
            stats["first"],
            stats["steps"],
            fields["turns"],
            time.ctime(),
            flush=True,
        )
    print("ALL_DONE", name, flush=True)


if __name__ == "__main__":
    set_limit(120)
    root = Path(os.environ["RUN_ROOT"]).resolve()
    if sys.argv[1] == "serve":
        server(root)
    elif sys.argv[1] == "preload":
        KEYS = KEYS[1:2] + KEYS[3:]
        run(root, sys.argv[2], int(sys.argv[3]))
    else:
        run(root, sys.argv[1], int(sys.argv[2]))
