"""Apply the pre-validated seven-axis geometry to a disposable Fast harness copy."""

import shutil
import sys
from pathlib import Path

from prepare_hand import install


def prepare(root):
    source = Path(__file__).resolve().parents[3] / "Fast-RUA" / "harness"
    if root.resolve() == source.resolve():
        raise ValueError("use a separate harness copy")
    ik = root / "src/rua_harness/motion/ik.py"
    rules = root / "prompts/robotwin/01_rules.md"
    if ik.resolve() == (source / ik.relative_to(root)).resolve():
        raise ValueError("linked source tree")
    changes = [
        ("2.0, 2.0, 1.5, 1.0, 1.0, 0.5", "2.0, 2.0, 1.5, 1.0, 1.0, 1.0, 0.5"),
        ("np.eye(6)", "np.eye(len(q))"),
        (
            '"forearm", "wrist", "flange"',
            '"forearm", "wrist", "wrist2", "wrist3", "flange"',
        ),
        ("q[5] += turn", "q[-1] += turn"),
        ("rng.normal(0.0, 0.7, 6)", "rng.normal(0.0, 0.7, len(current))"),
    ]
    text = ik.read_text()
    for old, new in changes:
        if text.count(old) != 1:
            raise ValueError("expected unmodified pinned IK module")
        text = text.replace(old, new)
    install(root)
    shutil.copyfile(
        Path(__file__).with_name("real_proxy.py"), ik.parents[1] / "real_proxy.py"
    )
    ik.write_text(text)
    free = root / "prompts/sharpa_free/01_device.md"
    free.write_text(free.read_text().replace("There is no object. ", ""))
    msg = rules.read_text()
    rules.write_text(
        msg[: msg.index("You control")]
        + "You control the right Tianji arm and Sharpa hand in the R1 simulator "
        + msg[msg.index("through one tool") :]
    )


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
