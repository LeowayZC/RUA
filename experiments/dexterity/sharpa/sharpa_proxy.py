"""Install as an additional module in an isolated Fast-RUA harness copy."""

from rua_harness.benches.robotwin.proxy import Robot as Original
from rua_harness.robot.results import Status


class HandStatus(Status):
    def __repr__(self):
        return super().__repr__() + "\nright hand: " + str(self.hand)

    __str__ = __repr__


class Hand:
    def __init__(self, call):
        self.call = call

    def set_joint(self, joint, angle, *, ms=400):
        """Set one joint to an absolute angle in degrees."""
        return self.call("hand.set_joint", (joint, angle), {"ms": ms})

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return lambda *args, **kwargs: self.call("hand." + name, args, kwargs)


class Robot(Original):
    @property
    def hand(self):
        return Hand(self._call)

    def state(self):
        """Original arm fields plus measured right-hand joints and contacts."""
        status = super().state()
        if not hasattr(status, "hand"):
            return status
        result = HandStatus(status.step, status.step_limit, status.arms)
        result.hand = status.hand
        return result
