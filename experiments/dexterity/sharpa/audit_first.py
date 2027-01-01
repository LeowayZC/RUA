import json, hashlib, sys
from pathlib import Path
import numpy as np
from formal import load_episode, solved


def verify(path):
    r = json.loads((path / "scored.json").read_text())
    a = load_episode(r["task"], r["level"], r["seed"])
    assert r["initial"] == a.spec["initial"] and r["replay"] == a.spec["replay"]
    u = np.load(path / "right.npy", allow_pickle=False)
    assert r["right_sha256"] == hashlib.sha256(u.tobytes()).hexdigest()
    assert np.allclose(a.controls[0][29:], u[0, 1:]) and u[0, 0] == 0
    for j, row in enumerate(u):
        x = a.d.ctrl.copy()
        x[29:] = row[1:]
        end = int(u[j + 1, 0]) if j + 1 < len(u) else r["steps"]
        for _ in range(max(1, int(row[0])), end):
            a.step(x)
    assert (
        len(a.q) == r["steps"]
        and hashlib.sha256(np.asarray(a.q).tobytes()).hexdigest()
        == r["full_pose_sha256"]
    )
    assert solved(a) == r["result"]["success"] == r["score"]["success"]
    print(
        path.parent.name,
        r["task"],
        r["level"],
        r["seed"],
        r["steps"],
        r["initial"][:10],
        r["result"]["end"],
        a.verdict["success"],
        flush=True,
    )
    a.close()


if __name__ == "__main__":
    for path in sys.argv[1:]:
        verify(Path(path))
