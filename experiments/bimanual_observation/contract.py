"""Offline checks for bimanual SPAR observations and model replies. No robot I/O."""

from math import isfinite

POSE = ("x", "y", "z", "roll", "pitch", "yaw")
PARTS = {"left_arm": POSE, "right_arm": POSE,
         "left_gripper": ("width",), "right_gripper": ("width",)}


def check_fields(values):
    if not isinstance(values, dict) or values.keys() != PARTS.keys():
        raise ValueError("Expected both arms and both grippers")
    for part, fields in PARTS.items():
        row = values[part]
        if not isinstance(row, dict) or row.keys() != set(fields):
            raise ValueError(f"Wrong fields for {part}")
        for name in fields:
            n = row[name]
            if type(n) not in (float, int) or not isfinite(n):
                raise ValueError(f"Bad value for {part}.{name}")


def right_only_intent(change):
    """Describe, never execute, a proposal in the shared +Y-left robot frame."""
    check_fields(change)
    if any(change["left_arm"].values()) or change["left_gripper"]["width"]:
        raise ValueError("The proposal also moves the left side")
    width = change["right_gripper"]["width"]
    return {
        "forward_m": change["right_arm"]["x"] / 100,
        "right_m": -change["right_arm"]["y"] / 100,
        "up_m": change["right_arm"]["z"] / 100,
        "angle_changes_rad": [change["right_arm"][key] for key in POSE[3:]],
        "grip": "open" if width > 0 else "close" if width < 0 else "unchanged",
    }


def check_times(stamps, required, *, now_ns, max_age_ns, max_skew_ns):
    """All times must be capture timestamps from the same clock as now_ns."""
    required = tuple(required)
    if not required or set(stamps) != set(required):
        raise ValueError("Incomplete or unexpected stream set")
    if any(type(t) is not int or t < 0
           for t in (now_ns, max_age_ns, max_skew_ns, *stamps.values())):
        raise ValueError("Expected nonnegative integer nanoseconds")
    first, last = min(stamps.values()), max(stamps.values())
    if last > now_ns or now_ns - first > max_age_ns:
        raise ValueError("Future or stale observation")
    if last - first > max_skew_ns:
        raise ValueError("Streams too far apart")
