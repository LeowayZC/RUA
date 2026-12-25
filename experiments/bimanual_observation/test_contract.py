import unittest

from contract import PARTS, check_times, right_only_intent


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.change = {part: dict.fromkeys(fields, 0) for part, fields in PARTS.items()}

    def test_shared_frame(self):
        self.change["right_arm"].update(y=-10, pitch=0.4)
        intent = right_only_intent(self.change)
        self.assertEqual(intent["right_m"], 0.1)
        self.assertEqual(intent["angle_changes_rad"], [0, 0.4, 0])

    def test_grip_sign_only(self):
        for value, expected in ((0, "unchanged"), (0.2, "open"), (-1, "close")):
            self.change["right_gripper"]["width"] = value
            self.assertEqual(right_only_intent(self.change)["grip"], expected)

    def test_left_is_never_silently_dropped(self):
        for part, field in (("left_gripper", "width"), ("left_arm", "roll")):
            self.change[part][field] = 0.001
            with self.assertRaises(ValueError):
                right_only_intent(self.change)
            self.change[part][field] = 0

    def test_invalid_model_reply(self):
        for v in (True, "1", None, float("nan"), float("inf")):
            self.change["right_arm"]["yaw"] = v
            with self.assertRaises(ValueError):
                right_only_intent(self.change)
        with self.assertRaises(ValueError):
            right_only_intent({"arm": {}, "gripper": {}})

    def test_age_skew_and_missing_data(self):
        def check(data):
            check_times(data, ("camera", "arm"), now_ns=100, max_age_ns=20, max_skew_ns=5)
        check({"camera": 80, "arm": 85})
        for data in ({"camera": 90}, {"camera": 99, "arm": 101}, {"camera": 72, "arm": 73},
                     {"camera": 85, "arm": 99}, {"camera": 99, "arm": 99.0}):
            with self.assertRaises(ValueError):
                check(data)
