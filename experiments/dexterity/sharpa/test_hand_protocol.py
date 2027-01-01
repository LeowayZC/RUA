"""Protocol-only tests. No simulator or model required."""

import unittest
from hand_protocol import HandStream


class HandProtocolTest(unittest.TestCase):
    def setUp(self):
        self.stream = HandStream(["a", "b"], [(0, 80), (-10, 50)], {"a": 7, "b": 1})

    def test_absolute_and_relative(self):
        send = self.stream.accept
        self.assertEqual(send('{"hand_action":{"a":18}}'), {"a": 18})
        self.assertEqual(send('{"from_start_deg":{"a":5}}'), {"a": 12})
        self.assertEqual(send('{"from_start_deg":{"a":5}}'), {"a": 12})
        self.assertEqual(send('{"hand_action":{"b":-6}}'), {"a": 12, "b": -6})

    def test_atomic_rejection(self):
        send = self.stream.accept
        send('{"hand_action":{"a":8}}')
        for bad in (
            'not JSON', '{}', '{"hand_action":{}}', '{"hand_action":{"x":2}}',
            '{"hand_action":{"a":5,"b":55}}', '{"from_start_deg":{"a":78}}',
            '{"hand_action":{"a":true}}', '{"hand_action":{"a":NaN}}',
            '{"hand_action":{"a":2,"a":3}}', '{"mode":"native_grip","mode":"hold"}',
            '{"mode":"native_grip","hand_action":{"b":1}}',
        ):
            self.assertEqual(send(bad), {"a": 8})
            self.assertEqual(self.stream.mode, "joints")
            self.assertTrue(self.stream.feedback.startswith("rejected"))

    def test_mode_transitions(self):
        send = self.stream.accept
        self.assertEqual(send(""), {})
        self.assertEqual(self.stream.mode, "native_grip")
        self.assertEqual(send('{"mode":"hold"}'), {})
        self.assertEqual(self.stream.mode, "hold")
        send('{"hand_action":{"b":21}}')
        self.assertEqual(send('{"mode":"hold"}'), {"b": 21})
        self.assertEqual(send(""), {"b": 21})
        self.assertEqual(send('{"mode":"native_grip"}'), {})
        self.assertEqual(self.stream.mode, "native_grip")
        self.assertEqual(send('{"hand_action":{"a":15}}'), {"a": 15})


if __name__ == "__main__":
    unittest.main()
