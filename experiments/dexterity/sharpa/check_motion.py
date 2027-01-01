"""Hardware-only offline tests, no policy calls."""

import numpy as np
import basic, os, sys
from formal import load_episode, solved
from dex import tcp, Rotation


def stroke(name, t):
    a = basic.CURRENT = load_episode(t, 0, 0)
    p, R = tcp(a.d)
    if name == "fast":
        from fastchain import Link

        link = Link(a)
        x = link.move("goto", ("right", None), dict(by=[0, 0, 0.01]))
        assert x.reached, x
    elif name == "real":
        from fastpilot import Pilot

        s = Pilot(a)
        s.bench = "franka"
        s.dispatch("goto", (None,), dict(by=[0, 0, 0.01]))
    elif name == "spar":
        from sparpilot import Right, extended
        import json

        c = Right(a)
        msg = {k: dict.fromkeys(v, 0) for k, v in c.SCHEMA.items()}
        msg["right_arm"]["z"] = 1
        status = c.apply(extended(json.dumps(msg), c.SCHEMA))
        assert not status, status
    elif name == "ora":
        from orapilot import chunk
        from ora.utils.math_utils import rotmat_to_rot6d

        act = np.zeros((5, 20))
        act[:, 12] = np.arange(1, 6) * 0.002
        act[:, 13:19] = rotmat_to_rot6d(np.eye(3))
        act[:, 19] = 1 - a.aperture()
        assert chunk(a, act, {}, (p, R)) == 0
    elif name == "rpent":
        from rpilot import Sim

        sim = Sim(a)
        sim.apply(
            dict(arm="right", action="move_to", xyz=(p * 100 + [0, 0, 1]).tolist())
        )
        sim._sam3.c.close()
    else:
        raise ValueError(name)
    a.advance(500)
    dp = (tcp(a.d)[0] - p) * 1000
    print(
        name,
        t,
        dp.round(3),
        np.max(abs(a.d.ctrl[36:] - a.u0[36:])),
        solved(a),
        flush=True,
    )
    assert (
        np.linalg.norm(dp - [0, 0, 10]) < 2
        and np.allclose(a.d.ctrl[36:], a.u0[36:])
        and not solved(a)
    )


if __name__ == "__main__":
    stroke(sys.argv[1], int(sys.argv[2]))
