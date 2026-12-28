"""Atomic backend for the stock Fast-RUA simulator daemon, one fresh world per open."""

import json, time, sys
from pathlib import Path
import numpy as np
from rua_harness.benches import daemon
from rua_harness.benches.libero import server, sim as S
from rua_harness.benches.libero.cameras import CV_TO_GL
from rua_harness.benches.pose import shown_angles
from paired import Scene, BUDGET, save, registry
from run import state_key

MODULE = "rua_harness.benches.libero.server"

S.GRIP_SITE = "gripper0_grip_site"
S.FINGER_JOINTS = ("gripper0_finger_joint1", "gripper0_finger_joint2")


class AtomicRobot(server.control.Robot):
    def __init__(self, sim, log=None):
        robot = sim.rs.robots[0]
        ctrl = robot.controller
        assert sim.rs.action_dim == 7 and ctrl.use_delta
        # robosuite 1.4 applies OSC deltas in world coordinates.
        from types import SimpleNamespace

        cfg = SimpleNamespace(
            input_type="delta",
            origin_ori=np.eye(3),
            **{
                k: getattr(ctrl, k)
                for k in (
                    "name",
                    "kp",
                    "kd",
                    "output_min",
                    "output_max",
                    "input_min",
                    "input_max",
                )
            },
        )
        S.A.Arm.__init__(self, sim, cfg, robot.gripper, log=log)


server.control.Robot = AtomicRobot


class AtomicSim(S.LiberoSim):
    def __init__(self, task, **kw):
        self.task = task
        self.suite, self.index = S.P.parse_task(task)
        self.size = kw["size"]
        self.embodiment = kw["embodiment"]
        self.profile = kw["profile"]
        self.horizon = BUDGET
        assert (
            self.profile == "libero" and self.size == 512 and self.embodiment == "panda"
        )
        self.calibrated_cameras = None
        self.scene = self.renderer = None

    def reset(self, seed):
        import mujoco

        spec = json.loads(Path("active.json").read_text())
        r = spec["r"]
        self.out = Path(spec["out"])
        assert self.index == r["variant"] and seed == r["index"]
        if "start_sha256" in r:
            assert r in registry("manifest.json")
        else:
            assert seed < 5
        self.scene = Scene(r)
        self.env = self.scene.t.env
        self.model = self.scene.t.m
        self.data = self.scene.t.d
        self.model.vis.global_.offwidth = 832
        self.model.vis.global_.offheight = 624
        self.renderer = mujoco.Renderer(self.model, self.size, self.size)
        self.opt = mujoco.MjvOption()
        self.opt.geomgroup[0] = 0
        self.timings = {"physics_s": 0.0, "observation_s": 0.0}
        self.steps = 0
        self.success = False
        self.drawn = False
        self.to_start = np.linalg.inv(self.body_world(S.BASE_BODY))
        self._ids()
        S.A.check_tool_axes(
            self.model,
            self.data,
            self.site_id,
            S.SITE_TO_TOOL,
            pads=("gripper0_finger1_pad_collision", "gripper0_finger2_pad_collision"),
            hand="gripper0_right_gripper",
        )
        self.facts = dict(
            task=self.task,
            suite=self.suite,
            task_index=self.index,
            seed=seed,
            init_state=seed,
            instruction=self.scene.instruction,
            task_label=self.task,
            embodiment=self.embodiment,
            environment=self.profile,
            robot=type(self.rs.robots[0].robot_model).__name__,
            horizon=BUDGET,
            step_s=S.P.STEP_S,
            settle_steps=S.P.SETTLE_STEPS,
            camera_calibration=None,
            eef=self.eef_info(),
            initial_tool_angles=list(shown_angles(self.tcp()[:3, :3])),
            initial_camera_poses_cv={
                cam: (self.camera(cam)["pose"] @ CV_TO_GL).tolist()
                for cam in S.P.CAMERAS
            },
        )
        assert state_key(self.scene.t) == self.scene.start
        self.mark()
        return self.facts

    def mark(self):
        save(self.out / "state.json", {"steps": self.steps, "start": self.scene.start})

    def picture(self, cam, **kw):
        rr = self.renderer
        rr.update_scene(self.data, camera=S.P.CAMERAS[cam], scene_option=self.opt)
        if kw.get("segmentation"):
            rr.enable_segmentation_rendering()
            try:
                return rr.render()[::-1, :, ::-1].copy()
            finally:
                rr.disable_segmentation_rendering()
        rgb = rr.render()[::-1].copy()
        if not kw.get("depth"):
            return rgb
        rr.enable_depth_rendering()
        try:
            metric = rr.render()[::-1].astype("float64")
        finally:
            rr.disable_depth_rendering()
        near = self.model.vis.map.znear * self.model.stat.extent
        far = self.model.vis.map.zfar * self.model.stat.extent
        return rgb, np.clip((1.0 - near / metric) / (1.0 - near / far), 0.0, 1.0)

    def step(self, action):
        if self.over:
            return False
        t = time.perf_counter()
        self.scene.step(action)
        self.steps = len(self.scene.rows)
        self.success = bool(self.scene.reward)
        self.timings["physics_s"] += time.perf_counter() - t
        return not self.over

    def close(self):
        if self.scene is not None:
            if self.renderer:
                self.renderer.close()
            try:
                save(self.out / "trace.json", self.scene.record("pending"))
            finally:
                self.scene.close()
                self.scene = None


class Server(server.Server):
    def handle(self, op, args):
        try:
            return super().handle(op, args)
        finally:
            if self.sim is not None and self.sim.scene is not None:
                self.sim.mark()

    def op_close(self):
        self.warm = False
        return super().op_close()


def smoke():
    test = Server()
    for j in [0, 1, 18, 27]:
        r = registry("manifest.json")[j]
        out = Path(f"dryfast{j}")
        out.mkdir(exist_ok=True)
        save(Path("active.json"), dict(r=r, out=str(out)))
        test.open("libero_atomic_t" + str(r["variant"]), r["index"], profile="libero")
        try:
            sim = test.sim
            obs = sim.observe()
            assert state_key(sim.scene.t) == sim.scene.start
            for cam, depth in obs["depth"].items():
                print(
                    j,
                    cam,
                    depth.min(),
                    depth.max(),
                    obs["robot"][cam].sum(),
                    obs["images"][cam].shape,
                )
                assert np.isfinite(depth).all() and np.std(depth) > 0
            test.op_wait(5)
            assert sim.steps == 5
        finally:
            test.op_close()
    print("smoke passed")


if __name__ == "__main__":
    S.LiberoSim = AtomicSim
    if sys.argv[1] == "smoke":
        smoke()
    else:
        server.Server = Server
        sys.exit(daemon.main([MODULE, sys.argv[1], "--idle-s", "2700"]))
