"""Paired tabletop tasks. No simulation or model dependencies."""

from math import dist, hypot

PROFILES = dict(
    Push="move_playingcard_away",
    Pull="move_stapler_pad",
    Rotate="rotate_qrcode",
    Shake="shake_bottle",
)
ANGLES = (-45, 45, 90)


def setup(skill, r):
    if skill == "Push":
        return r["table"] and not r["contact"] and r["error"] > 0.07
    if skill == "Pull":
        return r["hold"] and r["table"] and r["error"] > 0.07
    return r["hold"] and not r["table"]


def update(j, r, prev):
    s, i = j.skill, j.initial
    v = i["variant"]
    p, p0 = r["p"], i["p"]
    if s in ("Push", "Pull"):
        dx, dy = (a - b for a, b in zip(i["goal"], p0))
        length = hypot(dx, dy)
        u = ((p[0] - p0[0]) * dx + (p[1] - p0[1]) * dy) / length
        du = ((p[0] - prev["p"][0]) * dx + (p[1] - prev["p"][1]) * dy) / length
        j.broken |= abs(p[2] - p0[2]) > 0.006 or r["up"] < 0.95
        if s == "Push":
            j.broken |= r["pinch"]
        track = r["contact"] if s == "Push" else r["hold"] and r["pinch"]
        j.travel = getattr(j, "travel", 0) + (du if track else 0.0)
        return (
            r["table"]
            and u >= 0.06
            and j.travel >= 0.05
            and dist(p[:2], i["goal"]) <= 0.02
        )
    j.gap = 0 if r["hold"] else getattr(j, "gap", 0) + 1
    j.broken |= j.gap > 5 or r["table"]
    if s == "Rotate":
        j.angle = getattr(j, "angle", 0) + (r["yaw"] - prev["yaw"] + 180) % 360 - 180
        j.broken |= dist(p, p0) > 0.03 or r["up"] < 0.95
        return r["hold"] and abs(j.angle - ANGLES[v]) <= 10
    # Schmitt-trigger reversals, four complete excursions along the requested axis.
    if not hasattr(j, "lo"):
        j.lo = j.hi = p0[v]
        j.sign = j.legs = 0
    x = p[v]
    j.lo = min(j.lo, x)
    j.hi = max(j.hi, x)
    if j.sign <= 0 and x - j.lo >= 0.06:
        j.sign, j.hi = 1, x
        j.legs += 1
    elif j.sign >= 0 and j.hi - x >= 0.06:
        j.sign, j.lo = -1, x
        j.legs += 1
    return j.legs >= 4 and not j.broken and r["hold"]
