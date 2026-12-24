import unittest

import numpy as np

from rgb_wrist import combine, rim_support


class WristTest(unittest.TestCase):
    def setUp(self):
        self.cam = np.array([0., -300., 150.])
        self.matrix = np.array([[500., 320., 0.], [0., 240., -500.], [0., 1., 0.]])
        self.rgb = np.zeros((480, 640, 3), dtype=np.uint8)
        self.profile = (0., 30., 149., 42.)
        self.rim = (150., 42.)

    def test_reject_flat_image(self):
        with self.assertRaisesRegex(ValueError, "uncertain wrist rim"):
            combine(self.rgb, self.cam, self.matrix, [0, 0], self.profile, self.rim)

    def test_check_rim_without_two_sides(self):
        self.rgb[:240] = 255
        xy, method = combine(self.rgb, self.cam, self.matrix, [0, 0], self.profile, self.rim)
        self.assertEqual(method, "rim_check")
        np.testing.assert_allclose(xy, [0, 0])

    def test_no_rim_behind_camera(self):
        support = rim_support(self.rgb, self.cam, self.matrix, [0, -500.], *self.rim)
        self.assertEqual(support, 0)

    def test_invalid_estimate(self):
        with self.assertRaisesRegex(ValueError, "invalid head"):
            combine(self.rgb, self.cam, self.matrix, [0, np.nan], self.profile, self.rim)
