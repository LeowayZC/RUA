"""Fixed-case LIBERO adapter. Keep the evaluator process separate from policy code."""

import argparse
import json
from pathlib import Path

import numpy as np
from run import prepare, simulate, state_key, tasks
from score import HZ, Scorer


def instruction(skill, i):
    if skill in ("Pick", "Place"):
        item = ("orange juice", "milk", "ketchup")[i]
        if skill == "Pick":
            return f"Pick up the {item} and hold it above the table."
        return f"Place the {item} in the basket and release it."
    part = ("top drawer", "bottom drawer", "microwave")[i % 3]
    return f"{skill} the {part}."


class Episode:
    """One atomic trial. Only send observe() to the policy, never the backend."""

    def __init__(self, skill, variant, index):
        self.skill = skill
        self.variant = variant
        self.index = index
        self.renderer = None
        self._trial = None
        self.scene = next(
            (name for s, i, j, name in tasks() if (s, i, j) == (skill, variant, index)),
            None,
        )
        if self.scene is None:
            raise ValueError("case is outside the fixed registry")

    def __enter__(self):
        if self._trial is not None:
            raise RuntimeError("already running")
        self._trial = simulate(self.scene, self.index, self.variant)
        try:
            _, initial = prepare(self._trial, self.skill)
            self.initial_hash = state_key(self._trial)
            self._judge = Scorer(self.skill, initial)
            self.done = False
            return self
        except BaseException:
            self.close()
            raise

    def close(self):
        if self.renderer:
            self.renderer.close()
            self.renderer = None
        if self._trial:
            self._trial.env.close()
            self._trial = None

    def __exit__(self, *exc):
        self.close()

    def observe(self):
        import mujoco

        t = self._trial
        if t is None:
            raise RuntimeError("use with Episode(...)")
        if not self.renderer:
            self.renderer = mujoco.Renderer(t.m, 384, 512)
            self.render_options = mujoco.MjvOption()
            self.render_options.geomgroup[0] = 0
        frames = {}
        for cam in ("agentview", "robot0_eye_in_hand"):
            self.renderer.update_scene(
                t.d, camera=cam, scene_option=self.render_options
            )
            frames[cam] = self.renderer.render().copy()
        return {
            "instruction": instruction(self.skill, self.variant),
            "rgb": frames,
            "eef_xyz": t.tcp(),
            "eef_rotation": t.mat(),
            "jaw_width": float(t.d.qpos[7] - t.d.qpos[8]),
        }

    def step(self, action):
        """Consume one OSC_POSE command. Report (success, timeout) without state hints."""
        if self._trial is None or self.done:
            raise RuntimeError("inactive episode")
        a = np.asarray(action, dtype=np.float64)
        if a.shape != (7,) or not np.isfinite(a).all() or np.abs(a).max() > 1:
            raise ValueError("expected 7 finite OSC values in [-1, 1]")
        self._trial.env.step(a)
        ok = self._judge.step(self._trial.observe())
        timeout = not ok and self._judge.steps >= 15 * HZ
        self.done = ok or timeout
        return ok, timeout


def check(path):
    for skill, i, idx, _ in tasks():
        name = f"{skill}_{i}_{idx}"
        data = json.loads((path / (name + ".json")).read_text())
        with Episode(skill, i, idx) as episode:
            if episode.initial_hash != data["result"]["start_sha256"]:
                raise ValueError(f"initial state mismatch {name}")
            obs = episode.observe()
            if any(
                img.shape != (384, 512, 3) or not img.any()
                for img in obs["rgb"].values()
            ):
                raise ValueError("invalid RGB")
            for k, row in enumerate(data["rows"], start=1):
                ok, timeout = episode.step(row["action"])
                if ok or timeout:
                    break
            if not ok or k != data["result"]["first_pass_step"]:
                raise ValueError(f"unexpected termination {name}")
            print(name, k, obs["instruction"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Check the policy adapter against successful full traces."
    )
    parser.add_argument("traces", type=Path)
    check(parser.parse_args().traces)
