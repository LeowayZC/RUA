"""Offline regression for the six predicates and their time budget."""

import unittest
from atomic_score import Judge, WINDOW, LIMIT


class Predicates(unittest.TestCase):
    def check(self, skill, init, events, final, bad):
        j = Judge(skill, init)
        for r in events + [final] * (WINDOW - 1):
            self.assertFalse(j.step(r))
        self.assertTrue(j.step(final))
        self.assertEqual(j.first, WINDOW + len(events))
        j = Judge(skill, init)
        for r in bad + [bad[-1]] * WINDOW:
            self.assertFalse(j.step(r))

    def test_pick(self):
        start = dict(table=True, contact=False, p=[0, 0, 0.74])
        held = dict(table=False, hold=True, p=[0, 0, 0.83])
        self.check("Pick", start, [], held, [dict(held, hold=False)])
        j = Judge("Pick", start)
        for i in range(LIMIT + WINDOW):
            self.assertFalse(j.step(dict(held, hold=i > LIMIT - WINDOW)))

    def test_place(self):
        start = dict(hold=True, supported=False, table=False, dz=0.1, error=0.2)
        placed = dict(
            supported=True,
            contact=False,
            opened=1,
            error=0.01,
            tilt=3,
            dz=0.004,
            p=[0, 0, 0.75],
        )
        self.check("Place", start, [], placed, [dict(placed, tilt=20)])

    def test_open(self):
        start = dict(contact=False, opening=0, p=[0, 0, 0.8])
        end = dict(start, opening=0.75)
        self.check("Open", start, [dict(start, contact=True)], end, [end])
        with self.assertRaises(ValueError):
            Judge("Open", end)

    def test_press(self):
        start = dict(contact=False, travel=0, p=[0, 0, 0.74])
        press = dict(start, contact=True, travel=0.90)
        self.check("Press", start, [press], start, [press])

    def test_handover(self):
        start = dict(hold=True, other=False, giver=True, table=False, p=[0, 0, 0.98])
        both = dict(start, other=True)
        end = dict(both, hold=False, giver=False)
        self.check("Handover", start, [both], end, [end])
        self.check("Handover", start, [both], end, [dict(start, table=True), both, end])

    def test_strike(self):
        start = dict(hold=True, hit=False, head=[0, 0, 0.9], speed=0.08, p=[0, 0, 0.95])
        hit = dict(start, hit=True, gap=0.01, impact=0.003)
        self.check("Strike", start, [hit], start, [dict(hit, impact=0.0), start])
        self.check("Strike", start, [hit], start, [dict(hit, gap=0.12), start])
