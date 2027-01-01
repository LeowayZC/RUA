"""Install as an additional module in an isolated Fast-RUA harness copy."""

from rua_harness.benches.robotwin.proxy import Robot as Original


class Hand:
    def __init__(self, call):
        self.call = call

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return lambda *args, **kwargs: self.call("hand." + name, args, kwargs)


class Robot(Original):
    @property
    def hand(self):
        return Hand(self._call)
