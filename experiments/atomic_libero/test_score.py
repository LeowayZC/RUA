"""Adversarial checks on the scorer, independent of Python policy code."""

import unittest

from score import WINDOW, Scorer, evaluate, ready


def carton(**updates):
    state = {
        "xyz": [0.1, 0.2, 0.08],
        "contact": False,
        "held": False,
        "width": 0.08,
        "floor": False,
        "supported": True,
        "delta": [0.2, 0.2, 0.08],
        "clearance": 0.0,
    }
    state.update(updates)
    return state


def door(opening, contact=False, other=0):
    return {"opening": opening, "contact": contact, "others": [other]}


UP = carton(contact=True, held=True, width=0.053, supported=False, clearance=0.05)
IN = carton(floor=True, delta=[0.01, 0.02, 0.08], supported=False)


class Predicates(unittest.TestCase):
    def test_start_conditions(self):
        self.assertFalse(ready("Pick", UP))
        self.assertFalse(ready("Place", carton()))
        self.assertFalse(ready("Open", door(0.8)))
        self.assertFalse(ready("Close", door(0.664)))
        self.assertTrue(ready("Close", door(0.70)))
        with self.assertRaises(ValueError):
            Scorer("Close", door(0.2))
        with self.assertRaises(ValueError):
            Scorer("Pull", door(0.2))

    def test_hold_and_height(self):
        self.assertTrue(evaluate("Pick", carton(), [UP] * WINDOW)["success"])
        for bad in [
            {"held": False},
            {"width": 0},
            {"clearance": 0.049},
            {"supported": True},
        ]:
            self.assertFalse(evaluate("Pick", carton(), [UP | bad] * WINDOW)["success"])

    def test_drop_or_unstable(self):
        report = evaluate("Pick", carton(), [UP] * WINDOW + [carton()])
        self.assertFalse(report["success"])
        self.assertEqual(report["first_pass_step"], WINDOW)
        self.assertFalse(
            evaluate(
                "Pick", carton(), [UP] * WINDOW + [UP | {"xyz": [0.12, 0.2, 0.08]}]
            )["success"]
        )

    def test_place_requires_support_release_and_location(self):
        self.assertTrue(evaluate("Place", UP, [IN] * WINDOW)["success"])
        for bad in [
            {"floor": False},
            {"delta": [0.1, 0, 0.06]},
            {"width": 0.02},
            {"contact": True},
        ]:
            self.assertFalse(evaluate("Place", UP, [IN | bad] * WINDOW)["success"])

    def test_no_passive_motion_or_wrong_drawer(self):
        for skill, start, end in [("Open", 0, 0.7), ("Close", 0.8, 0.1)]:
            self.assertFalse(
                evaluate(skill, door(start), [door(end)] * WINDOW)["success"]
            )
            self.assertFalse(
                evaluate(
                    skill, door(start), [door(start, True, 0.2)] + [door(end)] * WINDOW
                )["success"]
            )
            self.assertTrue(
                evaluate(
                    skill, door(start), [door(start, True)] + [door(end)] * WINDOW
                )["success"]
            )

    def test_rebound_restarts_window(self):
        judge = Scorer("Open", door(0))
        for _ in range(WINDOW - 1):
            self.assertFalse(judge.step(door(0.81, True)))
        self.assertFalse(judge.step(door(0.6)))
        for _ in range(WINDOW - 1):
            self.assertFalse(judge.step(door(0.81)))
        self.assertTrue(judge.step(door(0.81)))

    def test_unstable_door(self):
        rows = [door(0.98, True)] + [door(0.8)] * (WINDOW - 1)
        self.assertFalse(evaluate("Open", door(0.05), rows)["success"])


if __name__ == "__main__":
    unittest.main()
