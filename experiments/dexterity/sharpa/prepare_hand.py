"""Prepare a free-space device profile in a private copy of Fast-RUA."""

import shutil
from pathlib import Path


def install(root):
    prompts = root / "prompts"
    src = prompts / "robotwin"
    dest = prompts / "sharpa_free"
    rules = (src / "01_rules.md").read_text()
    api = (src / "03_api.md").read_text()
    runtime = rules[rules.index("through one tool"):rules.index("How the episode ends")]
    finish = rules[rules.index("- There is no partial credit:"):].replace(
        "help(robot.goto)", "help(robot.hand.set_joint)"
    )
    cameras = api[api.index("Seeing and measuring"):api.index("Reading -")]
    # Keep the original runtime and camera API. Object handling instructions
    # and world geometry from a different robot do not apply to a fixed wrist.
    text = f"""# Hardware and runtime
You control only the right Sharpa Wave SE hand on a Tianji robot {runtime}
Both arms and wrists are fixed. There is no object. Only right finger joints move.
Use robot.hand for finger motion. The legacy robot.gripper('right',opening)
only couples all fingers together (1=open, 0=close). Arm methods goto and
home are locked here. No arm motion is required. Physics advances during
inference. The simulator ends a successful task automatically.
{finish}
# Right hand in the persistent Python tool
Read robot.state().hand or robot.hand.get_hand_state() for a dictionary:
joints_deg, contacts, forces_N, vel_deg_s, opening. Use exact joint keys.
robot.state().left and .right still describe the arms.
Available methods on robot.hand:
- set_joint(joint,angle) and set_joint_positions({{joint:angle,...}}) set absolute degrees.
- move_joint_delta(joint,angle) adds degrees to the previous target.
- set_finger(finger,angles) sets an array of absolute degrees.
- flex_finger(finger,amount) uses a fraction from 0 to 1.
- open_hand() returns all fingers to natural open.
- hand_fk(), finger_ik(finger,position_mm), move_fingertip(finger,position_mm)
  use Cartesian [x,y,z] millimetres in the wrist frame.
- get_contacts(), get_fingertip_forces(), wait(ms) in milliseconds.
Movements accept optional ms=400. Omitted joints keep their targets.
Fingers: thumb, index, middle, ring, pinky. Verify actual angles after motion.
Legacy robot.wait(n) uses 200 ms steps. robot.task gives the instruction.
Cameras: head, left_wrist, right_wrist. robot.image(cam) and robot.camera(cam)
return image and calibration. robot.things retains measured objects.
{cameras}"""
    dest.mkdir(exist_ok=True)
    (dest / "01_device.md").write_text(text)
    shutil.copyfile(
        Path(__file__).with_name("sharpa_proxy.py"),
        root / "src/rua_harness/sharpa_proxy.py",
    )


if __name__ == "__main__":
    import sys

    install(Path(sys.argv[1]))
