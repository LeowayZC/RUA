"""Per-episode ownership of the Sharpa finger targets for Ora's native stream."""

import json
import math


def unique(fields):
    if len(dict(fields)) != len(fields):
        raise ValueError("duplicate field")
    return dict(fields)


def decode(text):
    obj = json.loads(text, object_pairs_hook=unique)
    if not isinstance(obj, dict) or len(obj) != 1:
        raise ValueError("one command required")
    return next(iter(obj.items()))


def validate(values, names, limits, base=None):
    if not isinstance(values, dict) or not values:
        raise ValueError("empty joint map")
    target = {}
    for key, number in values.items():
        if key not in names:
            raise ValueError("unknown joint")
        if type(number) not in (int, float) or not math.isfinite(number):
            raise ValueError("invalid angle")
        absolute = float(number) + (base[key] if base is not None else 0.0)
        lo, hi = limits[names.index(key)]
        if not lo <= absolute <= hi:
            raise ValueError("outside joint limits")
        target[key] = absolute
    return target


class HandStream:
    """Empty output keeps the active mode. Only explicit native_grip releases ownership."""

    def __init__(self, names, limits, initial):
        self.names = list(names)
        self.limits = limits
        self.initial = dict(initial)
        self.targets = {}
        self.mode = "native_grip"
        self.feedback = "ready"

    def accept(self, text):
        try:
            key, value = decode(text)
            if key == "mode" and value == "native_grip":
                self.targets.clear()
                self.mode = "native_grip"
            elif key == "mode" and value == "hold":
                # Empty held targets freeze the actuator setpoints, including
                # the pose reached through native grip before an explicit hold.
                self.mode = "hold"
            elif key in ("hand_action", "from_start_deg"):
                goal = validate(
                    value,
                    self.names,
                    self.limits,
                    self.initial if key == "from_start_deg" else None,
                )
                self.targets.update(goal)
                self.mode = "joints"
            else:
                raise ValueError("unknown command")
            self.feedback = "accepted " + (value if key == "mode" else key)
        except (json.JSONDecodeError, TypeError, OverflowError, RecursionError):
            self.feedback = "rejected invalid JSON or number"
        except ValueError as exc:
            self.feedback = "rejected " + str(exc)[:48]
        return self.targets.copy()

    def prompt(self, state, task, *, formal=False):
        def vector(angles):
            return json.dumps(
                [round(angles[k], 3) for k in self.names], separators=(",", ":")
            )

        return (
            (
                "Control the Sharpa right fingers. Wrist constraints are in the task. "
                if formal
                else "Control the Sharpa right fingers only. Wrist locked. "
            )
            + "Return exactly one JSON object. "
            'Use {"hand_action":{...}} for absolute joint angles in degrees, '
            'or {"from_start_deg":{...}} for signed changes from the initial angles. '
            "Map exact joint names to numbers. Omit unchanged joints. "
            'Use {"mode":"hold"} to keep targets or {"mode":"native_grip"} to resume coupled grip. '
            "Rejected commands retain the previous mode and targets. "
            "Joint order: "
            + ",".join(self.names)
            + ". Start degrees: "
            + vector(self.initial)
            + ". Actual degrees: "
            + vector(state["joints_deg"])
            + ". Touch: "
            + json.dumps(state["contacts"], separators=(",", ":"))
            + ". Mode: "
            + self.mode
            + ". Last command: "
            + self.feedback
            + ". Task: "
            + task
        )
