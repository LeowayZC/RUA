"""Synthetic controls for the new physical predicates."""

import unittest
from atomic_score import Judge, WINDOW


class EasyCases(unittest.TestCase):
    def start(self, skill):
        held = skill != "Push"
        table = skill in ("Push", "Pull")
        return Judge(
            skill,
            dict(
                p=[0, 0, 0],
                goal=[0, 0.1],
                error=0.1,
                hold=held,
                pinch=held,
                contact=held,
                variant=0,
                table=table,
                up=1,
                yaw=-170,
            ),
        )

    def test_slide(self):
        for skill in ("Push", "Pull"):
            for fail in ("none", "lift", "wronggrip", "nocontact", "short"):
                j = self.start(skill)
                for k in range(1, WINDOW + 12):
                    row = dict(
                        j.initial,
                        p=[
                            0,
                            min(k, 10) * (0.006 if fail == "short" else 0.01),
                            0.01 if fail == "lift" and k == 3 else 0,
                        ],
                        contact=True,
                    )
                    if fail == "wronggrip":
                        row["pinch"] = not row["pinch"]
                    if fail == "nocontact":
                        row.update(contact=False, hold=False)
                    j.step(row)
                self.assertEqual(bool(j.first), fail == "none", (skill, fail))

    def test_turn(self):
        for angle, drift, ok in [(145, 0, True), (-125, 0, False), (145, 0.04, False)]:
            j = self.start("Rotate")
            for _ in range(WINDOW):
                j.step(dict(j.initial, p=[0, drift, 0], yaw=angle))
            self.assertEqual(bool(j.first), ok)

    def test_shake(self):
        for amplitude, n, drop, ok in [
            (0.07, 4, False, True),
            (0.04, 8, False, False),
            (0.07, 3, False, False),
            (0.07, 4, True, False),
        ]:
            j = self.start("Shake")
            for k in range(n):
                for _ in range(10):
                    j.step(
                        dict(
                            j.initial,
                            p=[amplitude * (1 - k % 2), 0, 0],
                            hold=not (drop and k == 1),
                        )
                    )
            self.assertEqual(bool(j.first), ok)


class Direction(unittest.TestCase):
    def test_use_path_to_first_pass(self):
        from easy_direction import inspect

        def item(axis):
            return dict(
                variant=axis,
                initial=dict(p=[0, 0, 0]),
                first=2,
                rows=[dict(p=p) for p in ([0.1, 0.01, 0.2], [0, 0, 0], [2, 0, 0])],
            )

        self.assertEqual(inspect(item(0))["travel_m"], [0.2, 0.02, 0.4])
        self.assertFalse(inspect(item(0))["axis_longest"])
        self.assertTrue(inspect(item(2))["axis_longest"])
