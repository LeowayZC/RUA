"""Run the scripted LIBERO sanity checks or replay their 7D OSC commands."""

import argparse
import hashlib
import json
import pickle
import zipfile
from pathlib import Path

import numpy as np
from score import HZ, WINDOW, evaluate, ready
from trial import SCENES, Trial


class StateReader(pickle.Unpickler):
    """Restrict the array types used by the trusted LIBERO initial-state archive."""

    def find_class(self, module, name):
        if (module, name) in {
            ("numpy.core.multiarray", "_reconstruct"),
            ("numpy", "ndarray"),
            ("numpy", "dtype"),
            ("_codecs", "encode"),
        }:
            return super().find_class(module, name)
        raise pickle.UnpicklingError(f"unexpected initial state type {module}.{name}")


def states_for(path):
    with zipfile.ZipFile(path) as archive:
        (name,) = [n for n in archive.namelist() if n.endswith("/data.pkl")]
        with archive.open(name) as data:
            array = StateReader(data).load()
    if (
        not isinstance(array, np.ndarray)
        or array.ndim != 2
        or not np.isfinite(array).all()
    ):
        raise ValueError("invalid state array")
    return array


def tasks():
    for i, scene in enumerate(SCENES):
        for idx in (21, 22, 23) if i == 8 else (20, 21, 22):
            for skill in (
                ("Pick", "Place") if i < 3 else ("Open",) if i < 6 else ("Close",)
            ):
                yield skill, i, idx, scene


def simulate(scene, idx, i):
    from libero.libero import get_libero_path
    from libero.libero.envs.env_wrapper import ControlEnv

    bddl = Path(get_libero_path("bddl_files")) / (scene + ".bddl")
    init = Path(get_libero_path("init_states")) / (scene + ".pruned_init")
    states = states_for(init)
    np.random.seed(idx)
    env = ControlEnv(
        str(bddl),
        use_camera_obs=False,
        has_offscreen_renderer=False,
        ignore_done=True,
        hard_reset=False,
        control_freq=HZ,
    )
    try:
        env.seed(idx)
        env.reset()
        env.set_init_state(states[idx])
        for _ in range(10):
            env.step(np.array([0.0] * 6 + [-1.0]))
        t = Trial(env, i)
        t.assets = [
            hashlib.sha256(path.read_bytes()).hexdigest() for path in (bddl, init)
        ]
        return t
    except BaseException:
        env.close()
        raise


def state_key(t):
    values = np.concatenate([t.d.qpos, t.d.qvel, t.d.ctrl, t.d.xpos.ravel()])
    if not np.isfinite(values).all():
        raise ValueError("nonfinite start")
    return hashlib.sha256(values.astype("<f8").tobytes()).hexdigest()


def replay(t, rows):
    for old in rows:
        a = np.asarray(old["action"])
        if a.shape != (7,) or not np.isfinite(a).all() or np.abs(a).max() > 1:
            raise ValueError("invalid recorded action")
        t.env.step(a)
        row = t.observe()
        row.update(phase=old["phase"], action=old["action"])
        t.rows.append(row)
        if t.record:
            t.record(t, row)


def prepare(t, skill, reference=None):
    setup = []
    if skill == "Place":
        if reference:
            replay(t, reference["setup"])
        else:
            t.pick()
        setup = t.rows
        t.rows = []
        if not evaluate("Pick", t.initial, setup)["success"]:
            raise ValueError("unstable prehold")
    initial = t.observe()
    if not ready(skill, initial):
        raise ValueError(f"{skill} setup failed in scene {t.i} {initial}")
    return setup, initial


def run(t, skill, i, idx, scene, reference, video, noop=False):
    setup, initial = prepare(t, skill, reference)
    start_hash = state_key(t)
    if video:
        video.start(t, skill, idx, initial)
        t.record = video.frame
    if noop:
        replay(
            t,
            [
                {
                    "phase": "idle",
                    "action": [0.0] * 6 + [1.0 if skill == "Place" else -1.0],
                }
            ]
            * (2 * WINDOW),
        )
    elif reference:
        replay(t, reference["rows"])
    elif skill == "Pick":
        t.pick()
    elif skill == "Place":
        t.place()
    else:
        t.door()
    report = evaluate(skill, initial, t.rows)
    report.update(
        skill=skill,
        scene=scene,
        variant=i,
        index=idx,
        start_sha256=start_hash,
        assets=t.assets,
        noop=noop,
    )
    if report["steps"] > 15 * HZ:
        raise ValueError("budget exceeded")
    if reference and (
        report != reference["result"]
        or initial != reference["initial"]
        or setup != reference["setup"]
        or t.rows != reference["rows"]
    ):
        raise ValueError(f"replay mismatch {i}/{idx} {skill}")
    if video:
        video.finish(report)
    return {"result": report, "initial": initial, "setup": setup, "rows": t.rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--replay", type=Path)
    parser.add_argument(
        "--demos", action="store_true", help="render one full episode per skill"
    )
    parser.add_argument("--demo-only", action="store_true")
    parser.add_argument("--noop", action="store_true", help="20 idle steps after setup")
    args = parser.parse_args()
    if args.noop and (args.replay or args.demos):
        parser.error("run idle controls separately")
    args.out.mkdir(parents=True, exist_ok=False)
    results = []
    for skill, i, idx, scene in tasks():
        demo = idx == 20 and i in (0, 3, 6)
        if args.demo_only and not demo:
            continue
        name = f"{skill}_{i}_{idx}"
        ref = (
            json.loads((args.replay / (name + ".json")).read_text())
            if args.replay
            else None
        )
        t = simulate(scene, idx, i)
        video = None
        try:
            if args.demos and demo:
                from render import Recorder

                video = Recorder(args.out / (name + ".mp4"))
            data = run(t, skill, i, idx, scene, ref, video, args.noop)
            (args.out / (name + ".json")).write_text(json.dumps(data, allow_nan=False))
            results.append(data["result"])
            print(name, results[-1]["success"], results[-1]["steps"], flush=True)
        finally:
            if video:
                video.close()
            t.env.close()
    (args.out / "summary.json").write_text(json.dumps(results, indent=2))
    if not all(r["success"] != args.noop for r in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
