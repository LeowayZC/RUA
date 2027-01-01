"""Run the upstream Fast-RUA episode loop and Python worker on a free-space R1 pilot."""

import sys, os, json, time
from pathlib import Path
import numpy as np
from rua_harness.runtime.session import Session
from rua_harness.runtime.episode import Episode, Settings
from rua_harness.vision.rgbd import DepthScene, DepthView
from rua_harness.vision.cameras import Camera, check_cam
from rua_harness.benches.robotwin.host import closing_yaw
from rua_harness.robot import results as RR
from basic import make, passed, header, TASKS
from dex import DIGITS, CAM, tcp

EXTRA = """This station is Tianji + right Sharpa Wave SE, table z=0 m. The device description here supersedes the default parallel gripper hardware description. robot.hand is available in the same persistent Python session. It provides get_hand_state(), get_contacts(), get_fingertip_forces(), hand_fk() in wrist mm, finger_ik(finger,position_mm), move_fingertip(finger,position_mm), set_joint(joint,angle), move_joint_delta(joint,angle), set_joint_positions({joint:degrees,...}), set_finger(finger,angles), flex_finger(finger,amount) with amount in [0,1], open_hand(), wait(ms). Optional ms=400 on moves. Omitted joints retain commands. Finger names: thumb,index,middle,ring,pinky. Legacy robot.gripper controls only coupled opening. No other high-level dexterity tools. Physics advances during inference. """


class Pilot(Session):
    bench = "robotwin"
    proxy = "rua_harness.sharpa_proxy"

    def __init__(self, a):
        super().__init__(
            {
                "task_name": f"T{a.t:02}-L{a.l}" if a.t else f"D{a.diag:02}",
                "eval_seed": a.s,
            }
        )
        self.a = a
        self.link = None
        self.done = False
        self.seen = []
        self.requests = []

    def open(self, settings, rec, attach):
        self.rec = rec
        self.attach = attach
        self.scene = DepthScene(
            settings.sam3_url,
            cams=list(CAM),
            check_cam=check_cam,
            log=rec.event,
            closing_yaw=closing_yaw,
        )
        self.scene.bind(
            self.views,
            hands={n: lambda n=n: tcp(self.a.d, n)[0] for n in ("left", "right")},
        )
        self.perception = True

    def views(self, cams=None):
        a = self.a
        out = {}
        for cam in CAM if cams is None else cams:
            z = a.view(cam, True)
            img = a.view(cam)
            c = a.d.cam(CAM[cam])
            M = np.eye(4)
            M[:3, :3] = c.xmat.reshape(3, 3)
            M[:3, 3] = c.xpos
            camera = Camera(
                cam,
                360 / np.tan(np.deg2rad(a.m.cam(CAM[cam]).fovy[0] / 2)),
                M,
                960,
                720,
            )
            out[cam] = DepthView(
                cam, img, z, camera, np.zeros(z.shape, bool), step=a.tick
            )
        return out

    def start_pictures(self):
        return list(self.frames().items())

    def frames(self):
        return {n: self.a.view(n) for n in CAM}

    @property
    def instruction(self):
        return header(self.a)

    def prompt_folder(self):
        if self.bench == "robotwin" and self.a.locked:
            return "sharpa_free"
        return super().prompt_folder()

    def card(self, s):
        if self.a.t:
            return "# Task card\nInstruction: " + self.instruction + "\n" + EXTRA, {}
        return (
            "# Task card\n\nInstruction (from the benchmark; it is authoritative): "
            + repr(TASKS[self.a.diag - 1])
            + "\nTask: D%02d (Sharpa free-space control)\n" % self.a.diag
            + (
                "Use robot.hand for the right fingers."
                if self.prompt_folder() == "sharpa_free"
                else EXTRA
            )
            + "\n"
            + self.instruction,
            {},
        )

    def timing_note(self):
        return "simulation advances during inference"

    @property
    def step(self):
        return self.a.tick

    @property
    def step_limit(self):
        return None

    @property
    def over(self):
        return self.done

    @property
    def verdict(self):
        return dict(success=self.done, step=self.a.tick)

    def over_text(self):
        return "Completed"

    def dispatch(self, name, args, kw):
        a = self.a
        self.seen.append(name)
        try:
            if self.done:
                raise ValueError("task already over")
            if name.startswith("hand."):
                op = name[5:]
                if op == "state":
                    op = "get_hand_state"
                if op == "move_fingertip" and (
                    len(args) > 2
                    or np.shape(args[1] if len(args) == 2 else kw.get("position_mm"))
                    != (3,)
                ):
                    raise ValueError(
                        "move_fingertip(finger, [x,y,z]) takes wrist mm. Use set_joint(joint, angle) for degrees."
                    )
                try:
                    return a.command(op, *args, **kw)
                except KeyError as e:
                    raise ValueError(
                        "Unknown key. Read robot.state().hand['joints_deg'] for joint names."
                    ) from e
            if name == "depth":
                return a.view(args[0], True)
            if name == "wait":
                if not 1 <= args[0] <= 200:
                    raise ValueError("n expected in 1..200")
                return a.command(
                    "wait", int(args[0] * (40 if self.bench == "franka" else 200))
                )
            if (
                name in ("goto", "home", "gripper")
                and a.t
                and not a.locked
                and self.bench != "franka"
            ):
                from fastchain import Link

                if self.link is None:
                    self.link = Link(a)
                return self.link.move(name, args, kw)
            if (
                name in ("goto", "home")
                and self.bench == "franka"
                and a.t
                and not a.locked
            ):
                from scipy.spatial.transform import Rotation as Rot

                p, R = tcp(a.d)
                u = a.d.ctrl.copy()
                if name == "home":
                    u[29:36] = a.u0[29:36]
                else:
                    if args[0] is not None:
                        p = np.asarray(args[0], float)
                    if kw.get("by") is not None:
                        p = p + np.asarray(kw["by"], float)
                    if kw.get("rpy_deg") is not None:
                        R = Rot.from_euler(
                            "xyz", kw["rpy_deg"], degrees=True
                        ).as_matrix()
                    u[29:36] = a.wrist_ik(p, R)
                if not kw.get("dry_run"):
                    a.trajectory(u, int(1000 * (kw.get("duration") or 1.0)))
                return self.dispatch("state", (), {})
            if name == "gripper":
                if self.bench == "franka":
                    args = ("right", *args)
                if args[0] != "right":
                    raise ValueError("left locked")
                u = a.d.ctrl.copy()
                u[36:] = a.grip(args[1])
                a.trajectory(u, 500)
                return RR.Grip("right", a.aperture(), 0.09 * a.aperture(), None)
            if name == "state":
                if self.bench == "franka":
                    x, R = tcp(a.d)
                    return dict(
                        xyz=x.tolist(),
                        rpy_deg=__import__("scipy")
                        .spatial.transform.Rotation.from_matrix(R)
                        .as_euler("xyz", degrees=True)
                        .tolist(),
                        joints=a.d.qpos[29:36].tolist(),
                        opening=a.aperture(),
                        hand=a.state(),
                    )
                status = RR.Status(
                    a.tick,
                    None,
                    {
                        s: RR.ArmStatus(
                            s,
                            tuple(tcp(a.d, s)[0]),
                            __import__(
                                "rua_harness.motion.driver", fromlist=["display_angles"]
                            ).display_angles(tcp(a.d, s)[1]),
                            a.aperture() if s == "right" else 1.0,
                            a.aperture() if s == "right" else 1.0,
                            None,
                            tuple(a.d.qpos[i : i + 7]),
                            0,
                            0,
                        )
                        for s, i in [("right", 29), ("left", 0)]
                    },
                )
                status.hand = a.state()
                status.right.hand = status.hand
                return status
            if name == "task":
                return self.instruction
            if name == "image":
                return a.view(args[0])
            if name == "look":
                cams = args[0]
                for c in (
                    CAM if cams == "all" else [cams] if isinstance(cams, str) else cams
                ):
                    self.attach(c, a.view(c), c)
                return "pictures attached after this cell"
            if name in ("find", "measure", "things"):
                return getattr(self.scene, name)(*args, **kw)
            if name == "camera":
                return self.views([args[0]])[args[0]].camera.info()
            if name == "to_pixel":
                return self.views([args[1]])[args[1]].camera.pixel(args[0])
            if name == "to_world":
                v = self.views([args[0]])[args[0]]
                xy = args[1]
                z = kw.get("z")
                if z is not None:
                    point = v.camera.on_plane(np.array([xy]), z)[0]
                else:
                    depth = v.depth_at(xy, robot_too=True)
                    if depth is None:
                        raise ValueError("no depth")
                    point = v.back_project(
                        np.array([xy[0]]), np.array([xy[1]]), np.array([depth])
                    )[0]
                return RR.Spot(
                    tuple(point),
                    args[0],
                    tuple(xy),
                    "plane" if z is not None else "depth",
                )
            if name in ("goto", "home"):
                raise ValueError(
                    "arm locked for this task. Finger control is available as robot.hand.set_joint(joint,angle), robot.hand.set_joint_positions({joint:degrees,...}), robot.hand.flex_finger(finger,amount), robot.hand.open_hand(), robot.hand.wait(ms)."
                )
            raise ValueError("unknown operation")
        finally:
            self.done = self.done or passed(a)

    def conclude(self, timeout_s):
        return self.verdict

    def close(self):
        if hasattr(self, "scene"):
            self.scene.close()
        self.a.close()


class Run(Episode):
    def _setup(self):
        super()._setup()
        ask = self.gateway.ask

        def timed(*a, **kw):
            start = time.monotonic()
            reply = ask(*a, **kw)
            elapsed = time.monotonic() - start
            self.session.requests.append(elapsed)
            self.session.a.advance(round(1000 * elapsed))
            self.session.done = self.session.done or passed(self.session.a)
            return reply

        self.gateway.ask = timed


def run(i, s, out, model, port, turns=40, script=""):
    a = make(i, s)
    session = Pilot(a)
    if "real" in model.lower():
        session.bench = "franka"
        session.proxy = "rua_harness.real_proxy"
    settings = Settings(
        script=script,
        reasoning_effort="",
        api_base=f"http://127.0.0.1:{port}/v1",
        model=model,
        api_key_file="",
        max_turns=turns,
        budget_s=7200,
        sam3_url="http://127.0.0.1:19532",
        depth=True,
    )
    ep = Run(session, settings, out)
    ep.run()
    result = dict(
        task=i,
        seed=s,
        model=model,
        success=session.done,
        calls=session.seen,
        requests=session.requests,
        measured=a.state(),
        hand_events=a.calls,
        end=ep.end,
        errors=ep.errors + session.errors,
        step=a.tick,
    )
    print(json.dumps(result), flush=True)
    return result


if __name__ == "__main__":
    run(
        1,
        0,
        Path(os.environ["CACHE"]) / "fast-smoke",
        "fast-rua-9b-sft",
        19531,
        5,
        os.environ.get("RUA_HARNESS_SCRIPT", ""),
    )
