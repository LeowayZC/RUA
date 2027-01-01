"""Simulated controller only. Use the original single-arm client API."""

from rua_harness.real.franka.proxy import Robot as Original
from rua_harness.sharpa_proxy import Hand


class Robot(Original):
    @property
    def hand(self):
        return Hand(self._call)
