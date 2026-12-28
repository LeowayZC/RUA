"""Simulator-independent atomic task predicates. Observations are evaluator-only."""

from dataclasses import dataclass, field
from math import dist, hypot, isfinite

HZ = 20
WINDOW = HZ // 2
SKILLS = ("Pick", "Place", "Open", "Close")


def ready(skill, state):
    if skill == "Pick":
        return (
            state["supported"]
            and not state["contact"]
            and state["width"] > 0.06
            and abs(state["clearance"]) < 0.005
        )
    if skill == "Place":
        return (
            state["held"]
            and state["clearance"] >= 0.05
            and not state["floor"]
            and hypot(*state["delta"][:2]) > 0.10
        )
    if skill == "Open":
        return state["opening"] <= 0.10 and not state["contact"]
    if skill == "Close":
        return state["opening"] >= 0.70 and not state["contact"]
    raise ValueError(skill)


@dataclass
class Scorer:
    skill: str
    initial: dict
    touched: bool = False
    other_moved: bool = False
    window: list = field(default_factory=list)
    steps: int = 0
    success: bool = False

    def __post_init__(self):
        if not ready(self.skill, self.initial):
            raise ValueError(f"invalid {self.skill} start")

    def step(self, s):
        self.steps += 1
        self.touched |= s["contact"]
        if self.skill == "Pick":
            valid = (
                s["held"]
                and s["clearance"] >= 0.05
                and not s["supported"]
                and s["width"] > 0.004
            )
        elif self.skill == "Place":
            x, y, z = s["delta"]
            valid = (
                not s["contact"]
                and s["floor"]
                and s["width"] >= 0.06
                and abs(x) <= 0.050
                and abs(y) <= 0.050
                and 0.018 < z < 0.145
            )
        else:
            self.other_moved |= any(
                abs(x - y) > 0.1
                for x, y in zip(s["others"], self.initial["others"], strict=True)
            )
            opened = s["opening"]
            valid = (
                self.touched
                and not self.other_moved
                and isfinite(opened)
                and (opened >= 0.70 if self.skill == "Open" else opened <= 0.10)
            )
        if not valid:
            self.window.clear()
        else:
            self.window.append(s)
            self.window = self.window[-WINDOW:]
        if len(self.window) < WINDOW:
            self.success = False
        elif self.skill in ("Pick", "Place"):
            self.success = all(dist(r["xyz"], s["xyz"]) <= 0.010 for r in self.window)
        else:
            self.success = all(abs(r["opening"] - opened) <= 0.05 for r in self.window)
        return self.success


def evaluate(skill, initial, rows):
    scorer = Scorer(skill, initial)
    first = None
    for s in rows:
        if scorer.step(s) and first is None:
            first = scorer.steps
    return {
        "success": scorer.success,
        "first_pass_step": first,
        "steps": scorer.steps,
        "seconds": scorer.steps / HZ,
        "touched": scorer.touched,
        "wrong_drawer": scorer.other_moved,
    }
