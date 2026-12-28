"""Use SPAR's synchronous HTTP client and native LIBERO motion controller."""

import argparse, contextlib, json
import urllib.request
from pathlib import Path
import mujoco
from paired import BUDGET, Scene, key, registry, metered, save
from eval_libero import LiberoMotionController as Motion, LIBERO_ENV_PROMPT
from spar.inference.edge_engine import OpenAIVLLMActionClient, parse_and_validate_action
from spar.inference.suffix_spec import AnchoredCompactionConfig


def run(r, port, model, limit):
    scene = Scene(r)
    with contextlib.closing(scene):
        scene.t.m.vis.global_.offheight = 624
        scene.t.m.vis.global_.offwidth = 832
        opt = mujoco.MjvOption()
        opt.geomgroup[0] = 0
        client = OpenAIVLLMActionClient(
            f"http://127.0.0.1:{port}/v1",
            model,
            LIBERO_ENV_PROMPT,
            scene.instruction,
            Motion.SCHEMA,
            temperature=0.0,
            max_tokens=160,
            enable_thinking=False,
            prefill_json_header=True,
            uuid_image_cache=False,
            compaction=AnchoredCompactionConfig(period_m=8, recent_window_w=6),
            episode_id=key(r),
        )
        reason = "limit"
        with (
            contextlib.closing(mujoco.Renderer(scene.t.m, 512, 512)) as renderer,
            metered(scene, port),
        ):
            while not scene.done and len(scene.calls) < limit:
                frames = []
                for tag, cam in [
                    ("agentview", "agentview"),
                    ("wrist", "robot0_eye_in_hand"),
                ]:
                    renderer.update_scene(scene.t.d, camera=cam, scene_option=opt)
                    # MuJoCo Renderer has already flipped the OpenGL rows.
                    frames.append((tag, renderer.render()[:, ::-1].copy()))
                state = Motion.state(scene, scene.observation)
                before = len(scene.calls)
                try:
                    action, raw, stats = client.step(state, frames)
                except (
                    ValueError,
                    TypeError,
                    KeyError,
                    AttributeError,
                    OverflowError,
                ) as e:
                    if len(scene.calls) != before + 1:
                        raise
                    text = client.det_prefix + (
                        scene.calls[-1]["choice"]["message"]["content"] or ""
                    )
                    try:
                        parse_and_validate_action(text, Motion.SCHEMA)
                    except (
                        ValueError,
                        TypeError,
                        KeyError,
                        AttributeError,
                        OverflowError,
                    ):
                        reason = "invalid_action"
                        scene.calls[-1].update(error=str(e)[:400])
                        break
                    raise
                assert len(scene.calls) == before + 1
                _, actions, _, done, status = Motion(
                    scene, scene.observation, action
                ).move(BUDGET - len(scene.rows))
                scene.calls[-1].update(action=action, outcome=status)
                print(
                    key(r),
                    len(scene.calls),
                    len(scene.rows),
                    round(scene.calls[-1]["ms"]),
                    status,
                    flush=True,
                )
                if done:
                    reason = "success" if scene.reward else "budget"
                    break
        return dict(model=model, **scene.record(reason))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("model")
    p.add_argument("port", type=int)
    p.add_argument("output", type=Path)
    p.add_argument("--warmup-only", action="store_true")
    args = p.parse_args()
    url = f"http://127.0.0.1:{args.port}/v1/models"
    with urllib.request.urlopen(url) as resp:
        assert json.load(resp)["data"][0]["id"] == args.model
    rows = registry("manifest.json")
    args.output.mkdir(exist_ok=True, parents=True)
    for k in (0, 1, 2):
        r = {x: rows[0][x] for x in ["scene", "variant", "skill"]}
        r["index"] = k
        obj = run(r, args.port, args.model, 1)
        print(
            "warm",
            k,
            obj["reason"],
            obj["calls"][0]["choice"]["message"]["content"][:180],
            flush=True,
        )
        save(args.output / f"warm{k}.json", obj)
    if args.warmup_only:
        return
    for r in rows:
        target = args.output / (key(r) + ".json")
        if target.exists():
            continue
        if (args.output / "STOP").exists():
            break
        obj = run(r, args.port, args.model, BUDGET)
        assert obj["calls"] and obj["reason"] != "limit"
        save(target, obj)
        print("END", key(r), obj["reason"], len(obj["calls"]), flush=True)


if __name__ == "__main__":
    main()
