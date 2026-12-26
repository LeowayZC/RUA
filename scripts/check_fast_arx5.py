"""Offline Fast-RUA reference contract check. No driver, service or device imports."""

import argparse
import ast
import subprocess
import sys
from pathlib import Path

REV = "5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1"


def require(ok, msg):
    if not ok:
        raise SystemExit(msg)


def check(root, angles):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()

    require(git("rev-parse", "HEAD") == REV, "Use the unmodified pinned Fast-RUA reference")
    require(not git("status", "--porcelain", "--untracked-files=all"), "Use a clean reference")
    src = root / "harness" / "src"
    base = src / "rua_harness"
    for script in ("examples/eval/start_eval_server.sh", "examples/eval/connect_remote_server.sh",
                   "serving/serve_vllm.sh", "harness/scripts/sam3_service.sh"):
        subprocess.run(["bash", "-n", str(root / script)], check=True)
    module = ast.parse((base / "runtime" / "episode.py").read_text(encoding="utf-8"))
    tools = next(ast.literal_eval(x.value) for x in module.body if isinstance(x, ast.Assign)
                 and any(isinstance(t, ast.Name) and t.id == "TOOLS" for t in x.targets))
    require({t["function"]["name"] for t in tools} == {"python", "finish"}, "Unexpected tools")
    print("PASS pinned source, four shell entry points, python + finish")

    sys.path.insert(0, str(src))
    from rua_harness.robot.proxy import Robot

    calls = []
    robot = Robot(lambda name, args, kwargs: calls.append((name, args, kwargs)))
    robot.goto("right", by=(0.1, 0.0, 0.0), dry_run=True)
    robot.gripper("right", "open")
    robot.home()
    name, args, opts = calls[0]
    require(name == "goto" and args == ("right", None) and opts["by"] == (0.1, 0, 0)
            and opts["dry_run"] and opts["grip"] is None, "Check goto signature")
    require(calls[1] == ("gripper", ("right", "open"), {}), "Check gripper signature")
    require(calls[2] == ("home", ("both",), {}), "Check home default")
    print("PASS in-memory recorder only. home() requests both arms. No host or driver.")
    if not angles:
        print("SKIP numeric frame checks. Add --angles in a NumPy environment.")
        return
    import numpy as np
    from rua_harness.benches import pose as forward
    from rua_harness.motion import pose as dual

    # The two conventions differ by a rotation about Z. No physical extrinsics here.
    change = np.array([[0., 1., 0.], [-1., 0., 0.], [0., 0., 1.]])
    np.testing.assert_allclose(change @ [.1, 0, 0], [0, -.1, 0], atol=1e-10)
    for triple in [(0, 0, 0), (90, 0, 0), (90, 90, 0), (32, -21, 17)]:
        native = dual.rotation_of(*triple)
        np.testing.assert_allclose(change @ native, forward.rotation_of(*triple), atol=1e-10)
        np.testing.assert_allclose(dual.rotation_of(*dual.angles_of(native)), native, atol=1e-10)
    np.testing.assert_allclose(abs(dual.rotation_of(90, 0, 0)[:, 1]), [1, 0, 0], atol=1e-10)
    print("PASS dual-arm +X right, 4 orientation checks. No physical calibration tested.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Pristine Fast-RUA reference checkout")
    parser.add_argument("--angles", action="store_true", help="Requires NumPy")
    opts = parser.parse_args()
    check(opts.root.resolve(), opts.angles)
