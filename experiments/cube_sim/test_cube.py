import unittest

import numpy as np
from color import measure
from score import score


class CarryTests(unittest.TestCase):
    def setUp(self):
        self.q = np.zeros((2000, 23))
        self.f = np.zeros((2000, 3))
        self.other = np.zeros(2000)
        self.q[:, 19] = 1
        self.q[:, 18] = 0.0285
        self.q[:, 14:16] = 0.041
        self.q[300:900, 14:16] = 0.028
        self.q[300:900, 18] += 0.04
        self.q[300:900, 17] = np.linspace(0, -0.1, 600)
        self.q[900:, 17] = -0.1
        self.f[:, 2] = 0.78
        self.f[300:900] = [5, 5, 0]

    def passed(self):
        return score(self.q, self.f, self.other)["passed"]

    def test_continuous_carry(self):
        self.assertTrue(self.passed())

    def test_push(self):
        self.q[:, 18] = 0.0285
        self.assertFalse(self.passed())

    def test_two_half_grasps(self):
        self.f[600, 1] = 0.0
        self.assertFalse(self.passed())

    def test_wrong_direction(self):
        self.q[:, 17] *= -1
        self.assertFalse(self.passed())

    def test_left_motion(self):
        self.q[400, 6] += 0.002
        self.assertFalse(self.passed())

    def test_overshoot(self):
        self.q[900:, 17] -= 0.017
        self.assertFalse(self.passed())

    def test_recontact(self):
        self.f[1740, 1] = 3.0
        self.assertFalse(self.passed())

    def test_tilt(self):
        self.q[-1, 19:23] = [0, 1, 0, 0]
        self.assertFalse(self.passed())

    def test_unplanned_contact(self):
        self.other[310] = 1
        self.assertFalse(self.passed())

    def test_nonfinite(self):
        self.f[333, 0] = np.nan
        with self.assertRaises(ValueError):
            self.passed()

    def test_head_geometry(self):
        rgb = np.zeros((200, 200, 3), dtype=np.uint8)
        eye = np.array([0.0, 0.0, 0.157])
        with self.assertRaises(ValueError):
            measure(rgb, eye, np.eye(3), 90)
        rgb[93:147, 63:117, :2] = 255
        np.testing.assert_allclose(
            measure(rgb, eye, np.eye(3), 90), [-0.01, -0.02], atol=1e-8
        )
