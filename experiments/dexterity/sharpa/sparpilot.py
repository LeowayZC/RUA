"""SPAR RoboDojo native evaluation loop, strict original actions with an optional right-hand field."""

import sys, os, time, json
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation as R
from basic import make, header, passed
from dex import tcp
from spar.inference import edge_engine as edge
from spar.rl_engine.envs.robodojo.controller import MotionController

sys.path.insert(0, str(Path(os.environ["SPAR"]) / "examples/eval"))
import eval_robodojo as base


class Right(MotionController):
    ORIGIN_CM = np.zeros(3)
    GRIPPER_FRAME = np.eye(3)

    def __init__(self, a):
        self.a = a

    def _measured_quantities(self):
        poses = {}
        fingers = {}
        for side in self.ARMS:
            p, r = tcp(self.a.d, side)
            poses[side] = [*p, *R.from_matrix(r).as_quat(scalar_first=True)]
            fingers[side] = [0.09 * (self.a.aperture() if side == "right" else 1.0), 0]
        return self.quantities(poses, fingers)

    def apply(self, act):
        a = self.a
        goals = self._goals(act)
        right = goals.get("right", {})
        u = a.d.ctrl.copy()
        h = act.get("right_hand")
        status = []
        if "left" in goals:
            status.append("left locked")
        if right.get("pose") is not None:
            if a.locked:
                status.append("right wrist locked")
            else:
                pose = right["pose"]
                try:
                    u[29:36] = a.wrist_ik(
                        pose[:3], R.from_quat(pose[3:], scalar_first=True).as_matrix()
                    )
                except ValueError:
                    status.append("unreachable TCP")
        if h and right.get("opening") is not None:
            raise ValueError("conflicting hand commands")
        if right.get("opening") is not None:
            u[36:] = a.grip(right["opening"])
        if h:
            for k, v in h.items():
                if k not in a.names:
                    raise ValueError("invalid joint")
                u[36 + a.names.index(k)] = np.deg2rad(v)
        if np.array_equal(u, a.d.ctrl):
            a.advance(40)
        else:
            a.trajectory(u, 400)
        return status


def extended(text, schema):
    try:
        return edge.parse_and_validate_action(text, schema)
    except ValueError:
        clean = text.split("</think>")[-1].strip()
        matches = edge.JSON_BLOCK_PATTERN.findall(clean)
        v = json.loads(
            matches[-1] if matches else clean[clean.find("{") : clean.rfind("}") + 1]
        )
        if not isinstance(v, dict) or not isinstance(v.get("right_hand"), dict):
            raise ValueError("bad hand action")
        return edge.parse_and_validate_action(
            text, {**schema, "right_hand": tuple(v["right_hand"])}
        )


class Env:
    def __init__(self, a, limit):
        self.a = a
        self.motion = Right(a)
        self.limit = limit
        self.log = []
        self.lat = []
        self.errors = []
        self.status = []

    def open(self):
        return self.obs() | {"instruction": header(self.a)}

    def obs(self):
        ok = passed(self.a)
        if ok or len(self.log) >= self.limit:
            return dict(done=True, env_end_reason="success" if ok else "control_limit")
        return dict(
            done=False,
            state=self.motion.state(),
            images=[self.a.view(k) for k in base.ROBODOJO_CAMERAS],
        )

    def step(self, action):
        try:
            self.status = self.motion.apply(action)
        except (ValueError, KeyError):
            self.status = ["invalid motion"]
        self.log.append((self.a.tick, action, self.status))
        return self.obs()

    def close(self):
        self.a.close()


def run(i, s, out, model, port, limit=45):
    a = make(i, s)
    env = Env(a, limit)

    class Client(edge.OpenAIVLLMActionClient):
        def step(self, state, frames):
            reminder = (
                edge.DEFAULT_TURN_REMINDER
                + " Sharpa actuals: "
                + json.dumps(a.state())
                + " "
                + str(env.status)
            )
            at = time.monotonic()
            try:
                return super().step(state, frames, reminder=reminder)
            except ValueError:
                raise
            except Exception as e:
                env.errors.append(type(e).__name__)
                raise
            finally:
                env.lat.append(time.monotonic() - at)
                a.advance(round(env.lat[-1] * 1000))

    # Isolated method globals keep the upstream four-field validator intact and usable by other clients.
    import types

    native = edge.OpenAIVLLMActionClient.step
    adapted = types.FunctionType(
        native.__code__,
        dict(native.__globals__, parse_and_validate_action=extended),
        native.__name__,
        native.__defaults__,
        native.__closure__,
    )
    adapted.__kwdefaults__ = native.__kwdefaults__

    class Transport(edge.OpenAIVLLMActionClient):
        step = adapted

    class Adapter(Client, Transport):
        pass

    def factory(instr):
        return Adapter(
            base_url=f"http://127.0.0.1:{port}/v1",
            model_name=model,
            environment_prompt=base.ROBODOJO_ENV_PROMPT
            + '\nHardware update: Tianji with a right Sharpa hand. The four original parts remain mandatory. You may add "right_hand" with any subset of the listed joint names and absolute targets in degrees. Set right_gripper width change to zero when using right_hand. A positive width change opens the whole hand and a negative change closes it.\n',
            instruction=instr,
            schema=base.ROBODOJO_SCHEMA,
            temperature=0.5,
            top_p=0.95,
            max_tokens=192,
            enable_thinking=False,
            prefill_json_header=True,
            episode_id=f"dex_{i}_{s}_{time.time_ns()}",
        )

    r = base.run_live_robodojo_episode(env, {"task_name": f"D{i:02}"}, factory)
    return dict(
        model=model,
        task=i,
        seed=s,
        calls=env.log,
        requests=env.lat,
        measured=a.state(),
        errors=env.errors,
        step=a.tick,
        success=r["success"],
        end=r["end_reason"],
    )
