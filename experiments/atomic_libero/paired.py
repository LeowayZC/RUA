"""Fixed atomic starts, shared scoring and raw local inference measurements."""

import contextlib, hashlib, http.client, io, json, time, urllib.request
from pathlib import Path
import numpy as np
from episode import instruction
from run import prepare, simulate, state_key, tasks
from score import Scorer, evaluate

BUDGET = 300


def canonical(x):
    return json.dumps(
        x, ensure_ascii=False, allow_nan=False, default=lambda v: v.tolist()
    )


def save(path, data):
    tmp = path.with_suffix(".part")
    tmp.write_text(canonical(data))
    tmp.replace(path)


def registry(path):
    entries = json.loads(Path(path).read_text())
    assert [
        (x["skill"], x["variant"], x["index"], x["scene"]) for x in entries
    ] == list(tasks())
    return entries


def key(r):
    return f"{r['skill']}_{r['variant']}_{r['index']}"


class Scene:
    def __init__(self, r):
        self.r = r
        self.instruction = instruction(r["skill"], r["variant"])
        self.rows = []
        self.calls = []
        self.t = simulate(r["scene"], r["index"], r["variant"])
        self.env = self.t.env.env
        self.sim, self.robots = self.env.sim, self.env.robots
        try:
            setup, self.initial = prepare(self.t, r["skill"])
            self.start = state_key(self.t)
            self.prehold = hashlib.sha256(canonical(setup).encode()).hexdigest()
            if "start_sha256" in r:
                assert (
                    self.start == r["start_sha256"] and self.t.assets == r["assets"]
                ), key(r)
            self.judge = Scorer(r["skill"], self.initial)
            self.observation = self.env._get_observations(force_update=True)
            self.done = False
            self.reward = 0
        except BaseException:
            self.t.env.close()
            raise

    def step(self, action):
        if self.done:
            return self.observation, self.reward, True, {}
        a = np.asarray(action, dtype=float)
        if a.shape != (7,) or not np.isfinite(a).all():
            raise ValueError("bad command")
        self.observation, _, _, info = self.t.env.step(a.copy())
        row = self.t.observe()
        row.update(action=a.tolist(), turn=len(self.calls))
        self.rows.append(row)
        self.reward = int(self.judge.step(row))
        self.done = bool(self.reward or len(self.rows) >= BUDGET)
        return self.observation, self.reward, self.done, info

    def record(self, reason):
        report = evaluate(self.r["skill"], self.initial, self.rows)
        assert report["success"] == bool(self.reward)
        return dict(
            case=key(self.r),
            instruction=self.instruction,
            skill=self.r["skill"],
            variant=self.r["variant"],
            index=self.r["index"],
            scene=self.r["scene"],
            assets=self.t.assets,
            start=self.start,
            prehold=self.prehold,
            initial=self.initial,
            rows=self.rows,
            calls=self.calls,
            reason=reason,
            **report,
        )

    def close(self):
        self.t.env.close()


def request(port, body, step):
    payload = json.loads(body)
    assert not payload.get("stream")
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=240)
    try:
        t = time.monotonic_ns()
        conn.request(
            "POST", "/v1/chat/completions", body, {"Content-Type": "application/json"}
        )
        resp = conn.getresponse()
        raw = resp.read()
        end = time.monotonic_ns()
        if resp.status != 200:
            raise RuntimeError((resp.status, raw[:700]))
        obj = json.loads(raw)
        reply = obj["choices"][0]
        stat = dict(
            step=step,
            t0=t,
            t1=end,
            ms=(end - t) / 1e6,
            model=payload["model"],
            usage=obj.get("usage"),
            choice=reply,
            sha256=hashlib.sha256(body).hexdigest(),
            images=body.count(b"data:image/"),
        )
        return raw, stat
    finally:
        conn.close()


@contextlib.contextmanager
def metered(scene, port):
    original = urllib.request.OpenerDirector.open

    def capture(self, req, *a, **kw):
        if (
            not isinstance(req, urllib.request.Request)
            or req.full_url != f"http://127.0.0.1:{port}/v1/chat/completions"
        ):
            return original(self, req, *a, **kw)
        raw, stat = request(port, req.data, len(scene.rows))
        scene.calls.append(stat)
        return io.BytesIO(raw)

    urllib.request.OpenerDirector.open = capture
    try:
        yield
    finally:
        urllib.request.OpenerDirector.open = original
