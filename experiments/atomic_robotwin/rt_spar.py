"""SPAR RoboTwin 2.0 synchronous Fast closed-loop adapter."""

import json, time, urllib.request
from pathlib import Path
import numpy as np
import eval_robotwin2 as upstream
from link import Episode


def run(model, port, out, skill="Pick", seed=100000, variant=0, turns=3):
    url = f"http://127.0.0.1:{port}/v1"
    with urllib.request.urlopen(url + "/models", timeout=10) as response:
        assert json.load(response)["data"][0]["id"] == model
    out = Path(out)
    out.mkdir(exist_ok=False)
    ep = Episode(skill, seed, variant)
    t = ep.t
    client = upstream.OpenAIVLLMActionClient(
        base_url=url,
        model_name=model,
        environment_prompt=upstream.ROBOTWIN_ENV_PROMPT,
        instruction=t.text,
        schema=upstream.DUAL_ARM_SCHEMA,
        temperature=0.0,
        top_p=1.0,
        max_tokens=192,
        enable_thinking=False,
        prefill_json_header=True,
        episode_id=out.name,
    )
    cmd = [
        t.robot.get_left_arm_real_jointState()[6],
        t.robot.get_right_arm_real_jointState()[6],
    ]
    calls = []
    try:
        for _ in range(turns):
            obs = t.get_obs()["observation"]
            state = upstream.robotwin_quantities_of_env(t)
            frames = [
                (name, obs[camera]["rgb"])
                for name, camera in zip(
                    ("head", "left_wrist", "right_wrist"),
                    ("head_camera", "left_camera", "right_camera"),
                )
            ]
            at = time.monotonic()
            action, raw, _ = client.step(state, frames)
            record = dict(
                action=action,
                raw=raw,
                client_s=time.monotonic() - at,
                before=len(ep.rows),
            )
            values = []
            for i, side in enumerate(("left", "right")):
                arm = side + "_arm"
                target = {k: state[arm][k] + action[arm][k] for k in state[arm]}
                delta = action[side + "_gripper"]["width"]
                if abs(delta) > 0.3:
                    cmd[i] = float(delta > 0)
                if all(abs(v) < 1e-4 for v in action[arm].values()):
                    pose = list(getattr(t.robot, "get_" + side + "_ee_pose")())
                else:
                    pose = upstream.spar_arm_to_robotwin_tcp_pose(target)
                values += pose + [cmd[i]]
            assert len(values) == 16 and np.isfinite(values).all()
            t.take_action(np.array(values, dtype=float), action_type="ee")
            record["after"] = len(ep.rows)
            calls.append(record)
            print(
                model,
                len(calls),
                record["before"],
                record["after"],
                ep.start,
                flush=True,
            )
            if t.check_success() or t.take_action_cnt >= t.step_lim:
                break
    finally:
        ep.save(out / "trace.json")
        (out / "calls.json").write_text(json.dumps(calls))
        t.close_env()


if __name__ == "__main__":
    import argparse

    cli = argparse.ArgumentParser()
    cli.add_argument("model")
    cli.add_argument("port", type=int)
    cli.add_argument("out")
    cli.add_argument("--skill", default="Pick")
    cli.add_argument("--seed", type=int, default=100000)
    cli.add_argument("--variant", type=int, default=0)
    cli.add_argument("--turns", type=int, default=3)
    run(**vars(cli.parse_args()))
