"""Ora uses its native FSQ stream. Optional commands only in an explicit chat response."""

import asyncio, time, json
import numpy as np
from PIL import Image
from ora.robot.client import Observation, StreamingPolicyClient, PolicyError
from ora.utils.math_utils import rotmat_to_rot6d, rot6d_to_rotmat
from basic import make, header, passed, TASKS
from dex import tcp
from hand_protocol import HandStream


def observe(a, hello):
    frames = []
    for cam, shape in zip(hello["camera_keys"], hello["camera_shapes"], strict=True):
        cam = (
            "left_wrist"
            if "left" in cam
            else "right_wrist"
            if "right" in cam
            else "head"
        )
        frames.append(
            np.asarray(
                Image.fromarray(a.view(cam)).resize(
                    (shape[1], shape[0]), Image.Resampling.BILINEAR
                )
            )
        )
    assert len(frames) == 3
    v = []
    for side in ("left", "right"):
        x, R = tcp(a.d, side)
        v.extend(
            [*x, *rotmat_to_rot6d(R), 1.0 - a.aperture() if side == "right" else 0.0]
        )
    return Observation(frames, np.asarray(v, np.float32))


def parse_explicit(text, a):
    def unique(fields):
        if len(dict(fields)) != len(fields):
            raise ValueError("duplicate fields")
        return dict(fields)

    msg = json.loads(text, object_pairs_hook=unique)
    if not isinstance(msg, dict) or set(msg) != {"hand_action"}:
        raise ValueError("envelope")
    h = msg["hand_action"]
    if not isinstance(h, dict) or not h:
        raise ValueError("empty joints")
    for k, v in h.items():
        if k not in a.names or type(v) not in (float, int) or not np.isfinite(v):
            raise ValueError("invalid joint")
        lo, hi = a.lim[a.names.index(k)]
        if not lo <= v <= hi:
            raise ValueError("invalid angle")
    return h


async def probe(s):
    a = make(1, s)
    try:
        async with StreamingPolicyClient("ws://127.0.0.1:19533") as policy:
            print(
                policy.hello["camera_keys"],
                policy.hello["camera_shapes"],
                policy.hello["action_space_id"],
                flush=True,
            )
            await policy.start(TASKS[0], seed=s)
            obs = observe(a, policy.hello)
            start = time.monotonic()
            turn = await policy.act(obs.images, obs.state)
            print(
                "native",
                s,
                time.monotonic() - start,
                turn.actions.shape,
                np.isfinite(turn.actions).all(),
                turn.actions[:, 19].round(3),
                flush=True,
            )
            start = time.monotonic()
            answer = await policy.chat(
                "Control the Sharpa right hand independently of wrist motion. "
                + header(a)
                + ' Reply only with a JSON object with exactly one key "hand_action", containing a nonempty map of joints to absolute angles in degrees. Omit unchanged joints. No markdown or explanation.',
                observation=obs,
                enable_thinking=False,
            )
            try:
                cmd = parse_explicit(answer, a)
            except (ValueError, TypeError):
                cmd = {}
            print(
                "explicit",
                s,
                time.monotonic() - start,
                len(answer),
                list(cmd),
                flush=True,
            )
            if cmd:
                a.command("set_joint_positions", cmd)
            obs = observe(a, policy.hello)
            turn = await policy.act(obs.images, obs.state)
            print(
                "resumed",
                s,
                turn.actions.shape,
                np.isfinite(turn.actions).all(),
                flush=True,
            )
    finally:
        a.close()


if __name__ == "__main__":
    for s in range(3):
        asyncio.run(probe(s))


def prompt(a, task):
    return (
        'You control the right hand. Send the commanded joints in degrees. Return a single JSON object. Key "hand_action" maps to an object. Its keys must be the exact joint names from the command, and its values are numbers. Use double quotes for keys. Valid names: '
        + str(a.names)
        + ". Command: "
        + task
    )


async def protocol(s):
    a = make(1, s)
    try:
        async with StreamingPolicyClient("ws://127.0.0.1:19533") as policy:
            await policy.start(
                "Exercise the right Sharpa hand. Keep the arm stationary.", seed=s
            )
            for name, value in [
                ("middle_PIP", 32 + s),
                ("thumb_IP", 40 + s),
                ("ring_PIP", 25 + s),
            ]:
                obs = observe(a, policy.hello)
                answer = await policy.chat(
                    prompt(a, f"Set only right {name} to {value} degrees."),
                    observation=obs,
                    enable_thinking=False,
                )
                cmd = {}
                try:
                    cmd = parse_explicit(answer, a)
                except (ValueError, TypeError):
                    pass
                if cmd:
                    a.command("set_joint_positions", cmd)
                obs = observe(a, policy.hello)
                step = await policy.act(obs.images, obs.state)
                print(
                    "B",
                    s,
                    name,
                    cmd,
                    cmd == {name: value},
                    step.actions.shape,
                    np.isfinite(step.actions).all(),
                    flush=True,
                )
    finally:
        a.close()


def chunk(a, actions, cmd, anchor, *, hold=False):
    if actions.shape != (5, 20) or not np.isfinite(actions).all():
        raise ValueError("invalid Ora actions")
    p, R = anchor
    prev = a.d.ctrl.copy()
    seq = []
    miss = 0
    for row in actions:
        u = prev.copy()
        if not a.locked:
            try:
                u[29:36] = a.wrist_ik(p + row[10:13], rot6d_to_rotmat(row[13:19]) @ R)
            except ValueError:
                miss += 1
        if cmd:
            for k, v in cmd.items():
                u[36 + a.names.index(k)] = np.deg2rad(v)
        elif not hold:
            u[36:] = a.grip(1.0 - float(np.clip(row[19], 0, 1)))
        seq.append(u)
    # 5 native samples at 30 Hz, all anchored at the observation. Delay each effector independently.
    for j in range(1, 168 + (0 if a.locked else 70) + 15):
        u = prev.copy()
        for delay, sl in ((15, slice(36, 58)), (85, slice(29, 36))):
            if j <= delay or (delay == 85 and a.locked):
                continue
            x = min(5.0, 0.03 * (j - delay))
            idx = int(np.ceil(x)) - 1
            start = seq[idx - 1] if idx else prev
            u[sl] = start[sl] + (seq[idx][sl] - start[sl]) * (x - idx)
        a.step(u)
    return miss


async def control(a, model, port, limit):
    events = []
    req = []
    reason = "control_limit"
    stream = HandStream(a.names, a.lim, dict(zip(a.names, np.degrees(a.start[36:58]))))
    decisions = []
    async with StreamingPolicyClient(f"ws://127.0.0.1:{port}") as policy:
        task = a.description if a.t else TASKS[a.diag - 1]
        await policy.start(task, seed=a.s)
        for j in range(limit):
            text = stream.prompt(a.state(), task, formal=bool(a.t))
            start = time.monotonic()
            try:
                answer = await policy.chat(text, enable_thinking=False)
            except PolicyError as e:
                if "context budget exhausted" not in str(e):
                    raise
                reason = "native_context"
                break
            req.append(time.monotonic() - start)
            cmd = stream.accept(answer)
            decisions.append(dict(mode=stream.mode, feedback=stream.feedback))
            a.advance(round(req[-1] * 1000))
            if passed(a):
                reason = "success"
                break
            anchor = tcp(a.d)
            obs = observe(a, policy.hello)
            start = time.monotonic()
            try:
                turn = await policy.act(obs.images, obs.state)
            except PolicyError as e:
                if "context budget exhausted" not in str(e):
                    raise
                reason = "native_context"
                break
            req.append(time.monotonic() - start)
            a.advance(round(req[-1] * 1000))
            if passed(a):
                reason = "success"
                break
            if turn.actions is None:
                reason = "closed"
                break
            miss = chunk(a, turn.actions, cmd, anchor, hold=stream.mode == "hold")
            events.append(
                dict(
                    step=a.tick,
                    hand=cmd,
                    mode=stream.mode,
                    feedback=stream.feedback,
                    actions=turn.actions.tolist(),
                    miss=miss,
                    chat_s=req[-2],
                    act_s=req[-1],
                )
            )
            if passed(a):
                reason = "success"
                break
    return dict(
        task=a.diag,
        seed=a.s,
        model=model,
        success=passed(a),
        end=reason,
        calls=events,
        decisions=decisions,
        step=a.tick,
        measured=a.state(),
        requests=req,
    )


def run(i, s, out, model, port, limit=45):
    a = make(i, s)
    try:
        return asyncio.run(control(a, model, port, limit))
    finally:
        a.close()
