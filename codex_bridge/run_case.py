"""Select an unscored debug case or a row from eval50, keeping upstream checkouts clean."""
import argparse
import csv
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import time
from bridge import DEFAULT_MODEL

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "fast": ("Fast-RUA", "5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1"),
    "pyrua": ("PyRUA-Lean", "fbabc0e341b0aad39cde12dd5c49e34a112846b3"),
}
DEBUG = {"libero": ("libero_spatial_t7", "40", ""),
         "robodojo": ("make_toast", "2", "0")}


def select(bench, index):
    if index is None:
        return DEBUG[bench]
    with (ROOT / "eval50/manifest.csv").open() as f:
        cases = [(r["config"],r["seed"],r["layout_id"]) for r in csv.DictReader(f)
                 if r["benchmark"] == bench]
    if not 1 <= index <= len(cases):
        raise SystemExit(f"case index must be 1..{len(cases)} for {bench}")
    return cases[index-1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("harness", choices=PINS)
    p.add_argument("bench", choices=DEBUG)
    p.add_argument("--model", default=DEFAULT_MODEL)
    p.add_argument("--index", type=int, help="1-based within benchmark. Default: held-out debug task")
    p.add_argument("--gpu", type=int, default=0)
    p.add_argument("--mesa-index", type=int, help="LIBERO only: software EGL device from check_host.sh --libero")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--run", action="store_true", help="start the simulation (default only prints)")
    args = p.parse_args()
    if args.mesa_index is not None and (args.bench != "libero" or args.mesa_index < 0):
        p.error("--mesa-index requires LIBERO and a nonnegative EGL device number")
    name, pin = PINS[args.harness]
    repo = ROOT / name
    if subprocess.check_output(["git","rev-parse","HEAD"],cwd=repo,text=True).strip() != pin:
        raise SystemExit("upstream revision changed")
    subprocess.run(["git","diff","--quiet","HEAD","--"],cwd=repo,check=True)
    task, seed, layout = select(args.bench,args.index)
    tag = f"{args.harness}-{task}-s{seed}-l{layout or 'na'}-{time.time_ns()}"
    out = ROOT / "runs" / tag
    env = os.environ.copy()
    token = env.pop("RUA_BRIDGE_TOKEN","")
    if args.run and not token:
        raise SystemExit("RUA_BRIDGE_TOKEN missing")
    env.update(OPENAI_API_KEY=token, NO_PROXY="127.0.0.1,localhost", no_proxy="127.0.0.1,localhost")
    if args.mesa_index is not None:
        vendor = "/usr/share/glvnd/egl_vendor.d/50_mesa.json"
        if args.run and not Path(vendor).is_file():
            raise SystemExit(f"Mesa EGL vendor missing: {vendor}")
        env.update(__EGL_VENDOR_LIBRARY_FILENAMES=vendor, LP_NUM_THREADS="4",
                   LIBGL_ALWAYS_SOFTWARE="1", PYRUALEAN_LIBERO_RENDER="cpu",
                   PYRUALEAN_LIBERO_EGL_DEVICE=str(args.mesa_index))
        print(f"Requested Mesa CPU rendering, EGL device {args.mesa_index}")
    url = f"http://127.0.0.1:{args.port}/{args.harness}/v1"
    if args.harness == "fast":
        env.update(API_BASE=url, MODEL=args.model, MODEL_PATH="", MODE="single",
                   RUA_HARNESS_API_KEY_FILE="", RUA_HARNESS_API_PROXY="",
                   TASK=task, SEED=seed, GPU=str(args.gpu),
                   EGL=str(args.mesa_index if args.mesa_index is not None else args.gpu),
                   PROFILE="libero", OUT_DIR=str(out), RUA_HARNESS_RESULT_DIR=str(out),
                   NAME=tag, EVAL_NUM="1", LAYOUTS=layout)
        cmd = ["bash", f"examples/eval/eval_{args.bench}.sh"]
    else:
        env.update(PYRUA_REUSE_RESPONSES="0", PYRUALEAN_API_KEY_ENV="OPENAI_API_KEY")
        if args.bench == "libero":
            suite, number = task.rsplit("_t",1)
            row = f"{suite}\t{number}\t{seed}"
        else:
            if seed != "2":
                raise SystemExit("Coder driver expects layout set 2")
            row = f"{task}\t{layout}"
        # The official driver resolves protocols/ relative to its own filename.
        driver = out / "driver"
        if args.run:
            (driver / "protocols").mkdir(parents=True)
            shutil.copyfile(repo / "eval/run.py",driver / "run.py")
            (driver / "protocols" / (args.bench+".tsv")).write_text(row+"\n")
        cmd = [sys.executable, str(driver / "run.py"), "--bench", args.bench,
               "--out", str(out), "--base-url", url, "--api-key-env", "OPENAI_API_KEY",
               "--model",args.model,"--slots",f"{args.gpu}:1","--attempts","1"]
        if args.bench == "libero":
            cmd.extend(["--sam3", env.get("PYRUALEAN_SAM3_ENDPOINT","127.0.0.1:8455")])
    print(f"{args.harness} {pin[:12]} {url} model={args.model} task={task} seed={seed} layout={layout or '-'}")
    print(shlex.join(cmd),flush=True)
    if args.run:
        sys.exit(subprocess.run(cmd,cwd=repo,env=env).returncode)


if __name__ == "__main__":
    main()
