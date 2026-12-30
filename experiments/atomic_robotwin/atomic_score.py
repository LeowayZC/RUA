"""Online substep predicates for dual grippers. No access to policy output."""

from collections import deque
from math import dist
import tools_score
from easy_score import PROFILES, setup, update

HZ = 250
WINDOW = HZ // 2
LIMIT = HZ * 30


def ready(skill, r):
    if skill in tools_score.PROFILES:
        return tools_score.ready(skill, r)
    if skill in PROFILES:
        return setup(skill, r)
    if skill == "Pick":
        return r["table"] and not r["contact"]
    if skill == "Place":
        return (
            r["hold"]
            and not r["supported"]
            and not r["table"]
            and r["dz"] > 0.05
            and r["error"] > 0.10
        )
    if skill == "Open":
        return r["opening"] <= 0.10 and not r["contact"]
    if skill == "Press":
        return r["travel"] < 0.10 and not r["contact"]
    if skill == "Handover":
        return r["hold"] and not r["other"] and not r["table"] and r["p"][2] > 0.88
    if skill == "Strike":
        return r["hold"] and not r["hit"] and r["head"][2] > 0.79
    raise ValueError(skill)


class Judge:
    def __init__(self, skill, initial):
        if not ready(skill, initial):
            raise ValueError((skill, "precondition", initial))
        self.skill, self.initial = skill, initial
        self.window = deque(maxlen=WINDOW)
        self.count = self.first = 0
        self.event = self.broken = False
        self.previous = initial

    def step(self, r):
        self.count += 1
        if self.count > LIMIT:
            return bool(self.first)
        s, prev = self.skill, self.previous
        self.previous = r
        if s in tools_score.PROFILES:
            valid = tools_score.update(self, r, prev)
            if s == "Scan":
                if valid and not self.broken and not self.first:
                    self.first = self.count
                return bool(self.first)
        elif s in PROFILES:
            valid = update(self, r, prev)
            if s == "Shake" and valid and not self.first:
                self.first = self.count
        elif s == "Pick":
            valid = (
                r["hold"]
                and not r["table"]
                and r["p"][2] - self.initial["p"][2] >= 0.05
            )
        elif s == "Place":
            valid = (
                r["supported"]
                and not r["contact"]
                and r["opened"] >= 0.8
                and r["error"] <= 0.025
                and r["tilt"] <= 15
                and abs(r["dz"]) < 0.015
            )
        elif s == "Open":
            self.event |= r["contact"]
            valid = (
                self.event
                and r["opening"] >= 0.70
                and dist(self.initial["p"], r["p"]) <= 0.01
            )
        elif s == "Press":
            self.event |= r["contact"] and prev["travel"] < 0.80 <= r["travel"]
            valid = self.event and r["travel"] <= 0.10 and not r["contact"]
        elif s == "Handover":
            self.broken |= r["table"] or (not self.event and not r["giver"])
            self.event |= r["hold"] and r["other"]
            valid = self.event and r["other"] and not r["giver"] and r["p"][2] > 0.86
        elif s == "Strike":
            self.broken |= not r["hold"]
            self.event |= (
                not prev["hit"]
                and r["hit"]
                and prev["speed"] >= 0.06
                and r["impact"] >= 0.0001
                and r["gap"] < 0.045
            )
            valid = self.event and not r["hit"] and r["head"][2] > 0.81
        if valid and not self.broken:
            self.window.append(r)
        else:
            self.window.clear()
        if not self.first and len(self.window) == WINDOW:
            if s == "Open":
                stable = all(
                    abs(x["opening"] - r["opening"]) <= 0.05 for x in self.window
                )
            else:
                stable = all(dist(x["p"], r["p"]) <= 0.010 for x in self.window)
            if stable:
                self.first = self.count
        return bool(self.first)
