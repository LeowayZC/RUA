"""Independent unscored motor test; never imported by a policy."""

from basic import make, passed, DIGITS
from dex import FINGERS, xyz, least_squares, np, mj


def pinch(a, name, target=4):
    sl = FINGERS[name]
    ix = np.r_[0:5, sl]
    d = a.k
    d.qpos[:58] = a.start
    init = a.curl[ix]

    def fun(q):
        d.qpos[36 + ix] = q
        mj.mj_kinematics(a.m, d)
        return np.r_[
            xyz(d, "thumb") - xyz(d, name) - np.array([0, target, 0]), (q - init) * 1.5
        ]

    r = least_squares(fun, init, bounds=a.m.jnt_range[36 + ix].T, max_nfev=100)
    h = a.open.copy()
    h[ix] = r.x
    return np.degrees(h)


def check(i, s):
    a = make(i, s)
    if i == 1:
        a.command("set_joint", "index_PIP", 20)
    if i == 2:
        a.command("flex_finger", "index", 0.65)
    if i == 3:
        for f in DIGITS:
            a.command("flex_finger", f, 0.8)
    if i in (4, 5):
        for f in DIGITS[1 : 2 if i == 4 else 5]:
            a.command("set_joint_positions", pinch(a, f), ms=640)
            a.advance(400)
            print(
                f,
                round(np.linalg.norm(xyz(a.d, "thumb") - xyz(a.d, f)), 3),
                a.contact[0],
                a.force.round(2),
            )
            if i == 5 and f != "pinky":
                a.command("open_hand", ms=600)
    if i == 6:
        a.command("open_hand")
    a.advance(3500)
    print(i, s, passed(a), flush=True)
    return passed(a)


if __name__ == "__main__":
    for i in range(1, 7):
        for s in range(3):
            check(i, s)
