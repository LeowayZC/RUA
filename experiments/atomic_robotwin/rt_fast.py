"""Serve the paired scenes to the Fast-RUA RoboTwin harness via its native socket."""

import os
from pathlib import Path
from rua_harness.benches import daemon
from rua_harness.benches.robotwin import sim, protocol as P
from link import Episode
from world import TASKS


if os.getenv("RUA_TOOLS5") == "1":
    from tools_score import PROFILES as TASKS
elif os.getenv("RUA_EASY4") == "1":
    from easy_score import PROFILES as TASKS


class Atomic(sim.TwinSim):
    @property
    def over(self):
        from atomic_score import LIMIT

        return (
            super().over
            or self.ep.judge.count >= LIMIT
            or self.step >= self.env.step_lim
        )

    def open(self, task, seed):
        self.close(False)
        self.task, self.seed = task, int(seed)
        variant = int(os.getenv("VARIANT", "0"))
        skill = next(k for k, v in TASKS.items() if v == task)
        self.ep = Episode(skill, self.seed, variant)
        self.env = self.ep.t
        assert self.env.task_name == task
        self.instruction = self.env.text
        self._bind()
        return dict(
            task=task,
            seed=self.seed,
            instruction=self.instruction,
            instruction_from="atomic",
            task_config="demo_clean",
            step_limit=P.step_limit(task),
            cameras=list(self.cams),
        )

    def close(self, clear_cache=True):
        if self.env is not None:
            self.ep.save(Path(os.environ["TRACE"]))
            super().close(clear_cache)


if __name__ == "__main__":
    sim.TwinSim = Atomic
    raise SystemExit(
        daemon.main(
            [
                "rua_harness.benches.robotwin.server",
                os.environ["SOCKET"],
                "--idle-s",
                "2400",
            ]
        )
    )
