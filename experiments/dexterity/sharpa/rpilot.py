"""RUA-R1: retain RPent rollout, conversation, checking, compaction and camera tools."""

import io, json, time, asyncio, types
import numpy as np
from PIL import Image
from scipy.spatial.transform import Rotation
from basic import make, header, passed
from dex import CAM, tcp
from robots.rl.toolkit import episode_tools, openai_tool_schemas, render_prompts
from robots.rl.perception import RecordedPerception
from robots.rl.geometry import Coordinates
from robots.rl.units import CENTIMETERS
from robots.rl.eval.rollout import rollout
from robots.rl.protocol.conversation import CompactionConfig
from rua_harness.vision.sam3_client import Sam3Client


class SAM:
    def __init__(self):
        self.c = Sam3Client("http://127.0.0.1:19532")

    def segment(self, raw_png, text_prompt=None, point=None, min_score=0.2):
        masks = self.c.segment(
            np.array(Image.open(io.BytesIO(raw_png)).convert("RGB")),
            text=text_prompt,
            points=[point[::-1]] if point is not None else None,
            min_score=min_score,
        )
        b = max(masks, key=lambda x: x.score, default=None)
        return types.SimpleNamespace(
            found=b is not None,
            score=b.score if b else 0.0,
            box=b.box if b else None,
            reason=None,
            mask=b.mask if b else None,
        )


class Sim(RecordedPerception):
    cameras = ("head", "left_wrist", "right_wrist")

    def __init__(self, a):
        self.a = a
        self.lat = []
        self.log = []
        self.coordinates = Coordinates(np.zeros(3), np.eye(3), table_height_m=0.0)
        self._init_perception(env=a, sam3_client=SAM(), check_cancelled=lambda: None)
        self.env_steps = 0

    def robot_state(self):
        state = dict(right_hand=self.a.state(), env_steps=self.env_steps)
        for side in ("right", "left"):
            p, R = tcp(self.a.d, side)
            state[side] = dict(
                xyz=(p * 100).round(3).tolist(),
                orientation_rpy=Rotation.from_matrix(R)
                .as_euler("xyz")
                .round(4)
                .tolist(),
                opening=self.a.aperture() if side == "right" else 1.0,
            )
        return state

    def capture(self, camera):
        a = self.a
        c = a.d.cam(CAM[camera])
        M = np.eye(4)
        M[:3, :3] = c.xmat.reshape(3, 3)
        M[:3, 3] = c.xpos
        f = 360 / np.tan(np.deg2rad(a.m.cam(CAM[camera]).fovy[0] / 2))
        return (
            a.view(camera),
            a.view(camera, True),
            dict(
                intrinsic_K=[[f, 0, 479.5], [0, f, 359.5], [0, 0, 1]],
                camera_to_world=M.tolist(),
            ),
        )

    def native_success(self):
        return passed(self.a)

    async def open_session(self, *args, **kwargs):
        self.record_observation()
        sys, user = render_prompts(
            "robotwin", max_actions_per_call=4, include_jaw_mm=True
        )
        tools = openai_tool_schemas(episode_tools(None, "robotwin", 4))
        p = next(
            t["function"]["parameters"]
            for t in tools
            if t["function"]["name"] == "execute_actions"
        )
        items = p["properties"]["actions"]["items"]
        items["oneOf"].append({"$ref": "#/$defs/RightHand"})
        items["discriminator"]["mapping"]["set_hand"] = "#/$defs/RightHand"
        p["$defs"]["RightHand"] = dict(
            type="object",
            required=["action", "arm", "joints"],
            additionalProperties=False,
            properties=dict(
                action=dict(type="string", const="set_hand"),
                arm=dict(type="string", const="right"),
                joints=dict(
                    type="object",
                    minProperties=1,
                    properties={
                        k: dict(type="number", minimum=float(lo), maximum=float(hi))
                        for k, (lo, hi) in zip(self.a.names, self.a.lim)
                    },
                    additionalProperties=False,
                ),
            ),
        )
        sys += "\nHardware update: Tianji with a right Sharpa hand. In execute_actions you may also use set_hand with arm right and joints, an object mapping any subset of joint names to absolute degrees. Omitted joints retain commands. set_gripper uses the whole hand. Angles for move_to remain in radians. State xyz is centimetres.\n"
        v = self.view_env(camera="all")
        return dict(
            system_prompt=sys,
            user_message=user,
            tools=tools,
            session_id="sharpa",
            initial_observation=header(self.a)
            + "\n"
            + json.dumps(self.robot_state())
            + "\n"
            + v.to_text(),
            image_cameras=list(self.cameras),
            environment="robotwin",
            done=False,
            success=False,
            truncated=False,
        ), v.images

    def apply(self, x):
        if x["arm"] != "right":
            raise ValueError("left locked")
        a = self.a
        if x["action"] == "set_hand":
            a.command("set_joint_positions", x["joints"])
            return
        u = a.d.ctrl.copy()
        if x["action"] == "set_gripper":
            u[36:] = a.grip(x["opening"])
        elif x["action"] == "move_to":
            p, R = tcp(a.d)
            if x.get("xyz") is not None:
                p = np.array(x["xyz"]) * 0.01
            if x.get("orientation_rpy") is not None:
                R = Rotation.from_euler("xyz", x["orientation_rpy"]).as_matrix()
            u[29:36] = a.wrist_ik(p, R)
        else:
            raise ValueError("unknown action")
        a.trajectory(u, 400)

    async def execute_batch(self, url, sid, items):
        out = []
        for name, params in items:
            self.log.append((self.a.tick, name, params))
            if name == "execute_actions":
                status = []
                for x in params["actions"]:
                    if self.native_success():
                        break
                    try:
                        self.apply(x)
                        status.append("executed")
                    except (ValueError, KeyError) as e:
                        status.append(str(e))
                    self.env_steps += 1
                    self.record_observation()
                text = json.dumps(
                    dict(
                        results=status,
                        final_state=self.robot_state(),
                        step=self.latest_step,
                    )
                )
                cam = params.get("observe", "all")
                images = [] if cam == "none" else self.view_env(camera=cam).images
            else:
                if name not in ("view_env", "segment", "back_project"):
                    raise ValueError(name)
                v = getattr(self, name)(**params)
                v.data = CENTIMETERS.payload(v.data)
                v.data["position_unit"] = "cm"
                text = v.to_text()
                images = v.images
            ok = self.native_success()
            out.append((dict(success=ok, done=ok, truncated=False, text=text), images))
        return out

    async def close_session(self, *args):
        self._sam3.c.close()
        self.a.close()


async def play(sim, model, port):
    async def ask(*args, **kw):
        t = time.monotonic()
        r = await rollout._post_llm_with_retry(*args, **kw)
        sim.lat.append(time.monotonic() - t)
        sim.a.advance(round(sim.lat[-1] * 1000))
        return r

    native = rollout.run_episode
    fn = types.FunctionType(
        native.__code__,
        dict(native.__globals__, SimPoolClient=lambda _: sim, _post_llm_with_retry=ask),
        native.__name__,
        native.__defaults__,
        native.__closure__,
    )
    fn.__kwdefaults__ = native.__kwdefaults__
    return await fn(
        model_url=f"http://127.0.0.1:{port}/v1",
        model_name=model,
        sim_url="inprocess",
        task=dict(environment="robotwin", task_name=f"D{sim.a.diag:02}"),
        max_turns=100,
        provider="sglang",
        compaction=CompactionConfig(
            max_messages=None,
            max_tokens=115000,
            context_window=131072,
            max_fraction=None,
            strategy="dynamic",
            keep_messages=10,
            keep_recent_images=4,
            keep_recent_thinking=4,
        ),
        save_trajectory=False,
    )


def run(i, s, out, model, port):
    a = make(i, s)
    sim = Sim(a)
    try:
        result, _ = asyncio.run(play(sim, model, port))
        return dict(
            model=model,
            task=i,
            seed=s,
            success=passed(a),
            step=a.tick,
            end=result["termination_reason"],
            calls=sim.log,
            measured=a.state(),
            requests=sim.lat,
        )
    finally:
        a.close()


if __name__ == "__main__":

    async def check():
        sim = Sim(make(1, 0))
        try:
            opening, img = await sim.open_session()
            print(len(img), len(opening["tools"]))
            out = await sim.execute_batch(
                "",
                "",
                [
                    ("back_project", dict(step=0, camera="head", pixel=[330, 200])),
                    ("segment", dict(camera="head", step=0, prompt="robot hand")),
                    (
                        "execute_actions",
                        dict(
                            actions=[
                                dict(
                                    action="set_hand",
                                    arm="right",
                                    joints={"index_PIP": 20},
                                )
                            ],
                            observe="none",
                        ),
                    ),
                ],
            )
            for r, v in out:
                print(r["text"][:95])
            sim.a.advance(3500)
            print(passed(sim.a))
        finally:
            await sim.close_session()

    asyncio.run(check())
