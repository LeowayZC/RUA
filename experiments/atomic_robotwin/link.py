"""Attach an independent atomic judge to both upstream control modes."""

import hashlib, os
from pathlib import Path
import json
import numpy as np

from atomic_score import Judge, LIMIT
from auditrt import sample, Monitor
from fixed import prepare
from world import make


def identity(t):
    values = [t.robot.left_entity.get_qpos(), t.robot.left_entity.get_qvel()]
    for entity in t.scene.get_all_actors():
        pose = entity.get_pose()
        values.extend([pose.p, pose.q])
    for art in t.scene.get_all_articulations():
        values.extend([art.get_qpos(), art.get_qvel()])
    data = np.concatenate(values).astype("<f8").round(6)
    data[data == 0] = 0
    return hashlib.sha256(data.tobytes()).hexdigest()


def case_identity(t, start):
    roots = []
    for art in t.scene.get_all_articulations():
        pose = art.get_root_pose()
        roots.extend([pose.p, pose.q])
    data = np.concatenate(roots).astype("<f8").round(6)
    data[data == 0] = 0
    return hashlib.sha256(start.encode() + data.tobytes() + t.text.encode()).hexdigest()


class Episode:
    def __init__(self, skill, seed, variant=0):
        self.t = t = make(skill, seed, variant)
        self.controls = []
        preset = os.environ.get("RT_PRESETS")
        key = f"{skill}_{variant}_{seed}"
        if preset:
            saved = json.loads((Path(preset) / (key + ".json")).read_text())
            self.controls = saved["controls"]
            for group in self.controls:
                for cmd in group.values():
                    if cmd and "position" in cmd:
                        for field in ("position", "velocity"):
                            cmd[field] = np.asarray(cmd[field])
                t.take_dense_action(group)
            if self.controls:
                from fixed import settle

                settle(t)
        else:
            dense = t.take_dense_action

            def observe(group, *args, **kw):
                self.controls.append(group)
                return dense(group, *args, **kw)

            t.take_dense_action = observe
            prepare(t)
            t.take_dense_action = dense
        self.start = identity(t)
        if preset and (self.start != saved["start"] or t.text != saved["text"]):
            raise ValueError("non-reproducible initial state: " + key)
        self.case_id = case_identity(t, self.start)
        self.initial = sample(t)
        if preset:
            manifest = Path(preset) / "cases.json"
            if self.initial != saved["initial"] or self.case_id != saved.get(
                "case_id", self.case_id
            ):
                raise ValueError("state mismatch: " + key)
            if (
                manifest.exists()
                and json.loads(manifest.read_text())[key] != self.case_id
            ):
                raise ValueError("case mismatch: " + key)
        self.judge = Judge(skill, self.initial)
        self.rows = []
        self.on_frame = None
        Monitor(t, self.tick)
        t.check_success = lambda **kw: bool(self.judge.first)
        t.phase = "Policy"

    def tick(self):
        row = sample(self.t, self.judge.previous)
        self.rows.append(row)
        self.judge.step(row)
        if self.on_frame:
            self.on_frame(self.t, row, self.judge)
        if self.judge.count >= LIMIT:
            self.t.step_lim = self.t.take_action_cnt

    def save(self, path):
        path.write_text(
            json.dumps(
                dict(
                    skill=self.t.skill,
                    variant=self.t.variant,
                    seed=self.t.seed,
                    text=self.t.text,
                    case_id=self.case_id,
                    start=self.start,
                    initial=self.initial,
                    rows=self.rows,
                    first=self.judge.first,
                    actions=self.t.take_action_cnt,
                    controls=self.controls,
                ),
                default=lambda v: v.tolist() if hasattr(v, "tolist") else float(v),
            )
        )
