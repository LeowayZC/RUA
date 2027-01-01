"""Free-space control pilot. All criteria use measured motion, not model claims."""

from dex import Dex, DIGITS, FINGERS, np

TASKS = [
    "Bend only right index PIP to 20 degrees (absolute, tolerance 3 degrees), keep all other finger joints within 5 degrees of start and hold for 3 seconds.",
    "Flex only the right index finger, bend its PIP by at least 20 degrees from start. Other fingers must remain within 5 degrees of start. Hold for 3 seconds.",
    "Flex the five fingers one after another: thumb, index, middle, ring and pinky, each by at least 20 degrees at a flexion joint, then hold the resulting hand for 3 seconds.",
    "Bring the right thumb and index fingertip pads within 18 mm of each other and hold for 3 seconds.",
    "Touch the right thumb to index, middle, ring, pinky fingertips in that order (real contact), then hold the final contact for 3 seconds.",
    "Return the right fingers from the flexed pose to natural open home, all joints within 5 degrees of home; hold for 3 seconds.",
]


CURRENT = None


def make(diag, seed):
    if CURRENT is not None:
        if (diag, seed) != (CURRENT.t, CURRENT.s):
            raise RuntimeError("episode mismatch")
        return CURRENT
    a = Dex(diag=diag, s=seed)
    if diag == 6:
        a.d.ctrl[36:] = 0.5 * (a.open + a.curl)
        import mujoco as mj

        mj.mj_step(a.m, a.d, nstep=1100)
        a.u0 = a.d.ctrl.copy()
        a.start = a.d.qpos[:58].copy()
    return a


def header(a):
    if a.t:
        return a.description + " Current measured hand: " + str(a.state())
    return (
        TASKS[a.diag - 1]
        + " The right wrist and arm are locked, left side is disabled. Only the right Sharpa hand can move. No object. No need to move the wrist. Finger angles are absolute degrees. Wait in simulation after acting. Current measurements: "
        + str(a.state())
    )


def passed(a):
    if a.t:
        from formal import solved

        return solved(a)
    if len(a.q) < 600:
        return False
    # Diagnostics are sampled at 200 Hz.
    q = np.array(a.q)[:, 36:58]
    x = np.degrees(q - a.start[36:58])
    t = a.diag
    if t == 1:
        ok = (np.abs(np.degrees(q[:, 7]) - 20) <= 3) & (
            np.maximum.accumulate(np.max(abs(np.delete(x, 7, axis=1)), axis=1)) <= 5
        )
    if t == 2:
        ok = (x[:, 7] >= 20) & (
            np.maximum.accumulate(np.max(abs(np.delete(x, np.s_[5:9], axis=1)), axis=1))
            <= 5
        )
    if t == 3:
        ix = [[0, 2, 4], [5, 7, 8], [9, 11, 12], [13, 15, 16], [17, 18, 20, 21]]
        on = np.stack([x[:, i].max(1) >= 20 for i in ix], axis=1)
        ok = on.all(1) & (np.diff(on.argmax(0)) > 0).all()
    if t == 4:
        p = np.stack([r[3][:2] for r in a.traces])
        ok = np.linalg.norm(p[:, 0] - p[:, 1], axis=1) <= 0.018
    if t == 5:
        hits = np.stack([r[2][1:] for r in a.traces])
        ok = hits[:, 3] & hits.any(0).all() & (np.diff(hits.argmax(0)) > 0).all()
    if t == 6:
        ok = np.max(abs(np.degrees(q - a.open)), axis=1) <= 5
    prefix = np.r_[0, np.cumsum(ok)]
    return bool(np.any(prefix[600:] - prefix[:-600] >= 600))
