"""Private formal evaluation bridge. Diagnostics cannot be counted as scored episodes."""

import json, os, hashlib
from pathlib import Path
import numpy as np
from dex import Dex, DIGITS
from judge import evaluate


def instructions(t, l):
    return (
        [
            f"Wrap the steel cup with the thumb and two or more other fingers, lift it at least 20 mm and carry it horizontally {[50, 75, 100][l]} mm to the right to hover above the green marker (10 mm tolerance). Keep it airborne.",
            f"Wrap the {[100, 200, 300][l]} g cylinder with the thumb and at least two other fingers and hold it at least 30 mm above its start with at most 5 mm slip.",
            "Pinch and lift the small cube by 20 mm using only thumb and index fingertip pads in opposition.",
            "Lift the disc 20 mm off its stand with only the thumb, index and middle fingertip pads in opposition.",
            "Press the central red key with the right index fingertip only, at least 4 mm for 200 ms. Do not actuate either neighbor. Release it until it springs back within 2 mm.",
            f"Use the middle fingertip alone to slide the block 25 mm to the right (tolerance {[6, 4, 2][l]} mm), then release. Do not press the rail.",
            f"Turn the held cube +{[15, 30, 45][l]} degrees about the palm normal (right wrist +x), within 5 degrees. Keep its center within 8 mm and keep it in the hand.",
            f"Slide the held rod in the hand {[10, 20, 30][l]} mm along its original axis toward the yellow dot, within 3 mm. Do not turn it more than 30 degrees or lose it.",
            "Insert the held round peg at least 20 mm into the round socket. Keep the axis within 5 degrees of vertical.",
            "Align the held square peg to its square socket within 4 degrees, then insert at least 15 mm.",
            f"Place the steel cup upright on the green mark (radius {[20, 10, 5][l]} mm, tilt within 10 degrees). Set it on the table before letting go. Withdraw the wrist at least 50 mm.",
            f"Stack the held block on the base block with at least {[60, 75, 90][l]} percent footprint overlap. Keep the base within 3 mm, release the top block and withdraw the wrist by at least 50 mm.",
        ][t - 1]
        + " Maintain the final state for three continuous seconds. Left side is locked. "
        + (
            "Right wrist and arm locked. Only fingers may move."
            if 5 <= t <= 8
            else "Use the right arm and Sharpa hand."
        )
    )


def load_episode(t, l, s):
    path = Path(os.environ["DEX_OUT"]) / f"{t:02}-{l}-{s}"
    spec = json.loads((path / "check.json").read_text())
    if not spec["success"] or [t, l, s] != [spec[k] for k in ("task", "level", "seed")]:
        raise ValueError("bad preflight")
    a = Dex(t, l, s)
    a.spec = spec
    a.goal = None if spec["goal"] is None else np.asarray(spec["goal"])
    a.description = instructions(t, l)
    a.verdict = None
    a.checked = 0
    # Match the first post-reset state used in the archived physical baseline.
    a.advance(1)
    if (
        hashlib.sha256(np.r_[a.q[0], a.controls[0]].tobytes()).hexdigest()
        != spec["initial"]
    ):
        raise ValueError("initial state mismatch")
    return a


def solved(a):
    if a.checked != a.tick:
        a.verdict = evaluate(
            a.t,
            a.l,
            np.asarray(a.q),
            np.asarray(a.controls),
            np.asarray(a.rec.samples),
            a.goal,
        )
        a.checked = a.tick
    return a.verdict["success"]


def review(t, l, s=0):
    a = load_episode(t, l, s)
    root = Path(os.environ["DEX_OUT"]) / f"{t:02}-{l}-{s}"
    ref = np.load(root / "cmd.npy", mmap_mode="r")
    for u in ref[a.spec["offset"] + 1 :]:
        a.step(u)
    assert solved(a) and a.verdict["first_ms"] == a.spec["first_ms"], (
        t,
        l,
        a.verdict,
        a.spec,
    )
    print(t, l, a.verdict["first_ms"], flush=True)


if __name__ == "__main__":
    import sys

    review(*map(int, sys.argv[1:]))
