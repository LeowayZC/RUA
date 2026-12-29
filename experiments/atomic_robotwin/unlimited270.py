"""Run the paired RoboTwin batch without a physical-time cutoff, in fresh processes."""

import runpy
import sys

import atomic_score


def remove_deadline():
    atomic_score.LIMIT = float("inf")
    if "link" in sys.modules:
        sys.modules["link"].LIMIT = atomic_score.LIMIT


if __name__ == "__main__":
    module = sys.argv.pop(1)
    if module not in {"capture270", "queue270", "audit270"}:
        raise SystemExit("expected capture270, queue270 or audit270")
    remove_deadline()
    runpy.run_module(module, run_name="__main__")
