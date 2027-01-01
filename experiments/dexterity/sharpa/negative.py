"""Mutate one evidence stream at a time, never the physical scene."""

import json
import os
from pathlib import Path

from judge import evaluate, np


def check(out):
    results = []
    for folder in sorted(out.glob("*")):
        if not (folder / "pose.npy").exists():
            continue
        row = json.loads((folder / "check.json").read_text())
        t, l = row["task"], row["level"]
        q, u, x = [
            np.load(folder / (n + ".npy"))[row["offset"] :]
            for n in ("pose", "cmd", "evidence")
        ]

        def judge(what, Q=q, U=u, X=x, positive=False, t=t, l=l, row=row):
            a = evaluate(t, l, Q, U, X, row["goal"])
            if a["success"] != positive:
                raise ValueError((t, l, what, a))
            results.append([t, l, what, a["success"]])

        judge("reference", positive=True)
        judge("idle", *(np.repeat(a[:1], 3500, axis=0) for a in (q, u, x)))
        new = evaluate(t, l, q, u, x, row["goal"])
        cut = new["first_ms"] - 1
        judge("early", q[:cut], u[:cut], x[:cut])
        Q = q.copy()
        X = x.copy()
        U = u.copy()
        if t == 1:
            Q[:, 58] = q[0, 58]
        if t == 2:
            Q[:, 60] = q[0, 60]
        if t in (3, 4):
            X[:, 10] = 1
        if t == 5:
            Q[20:270, 60] = 0.005
        if t == 6:
            X[:, 1] = X[:, 2]
            X[:, 2] = 0
        if t in (7, 8):
            U[200:, 30] += 0.12
        if t in (9, 10):
            Q[:, 58] += 0.04
        if t == 11:
            X[:, 10] = 1
        if t == 12:
            Q[200:, 65] += 0.008
        judge("task_negative", Q, U, X)
    assert len(results) == 144
    print("36 positives + 108 counterexamples passed")


if __name__ == "__main__":
    check(Path(os.environ["OUT"]))
