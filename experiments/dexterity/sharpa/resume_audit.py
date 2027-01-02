"""Read-only coverage check. Separate original decisions from context retries."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from progress_html import MODELS


def classify(path, model, release):
    score = path / "scored.json"
    pending = path / "pending.json"
    if score.exists() and pending.exists():
        raise ValueError(f"ambiguous status {path.name}")
    if score.exists():
        data = json.loads(score.read_bytes())
        key = f"T{data['task']:02}-L{data['level']}-S{data['seed']}"
        if key != path.name or data["diagnostics"] != release or data["result"]["model"] != model:
            raise ValueError(f"inconsistent score {path.name}")
        if data["result"]["success"] != data["score"]["success"]:
            raise ValueError(f"verdict conflict {path.name}")
        return "locked", score
    if pending.exists():
        reason = json.loads(pending.read_bytes())["reason"]
        invalid = path / "invalid.json"
        if model.startswith(("Fast-RUA-", "fast-rua-")) and invalid.exists():
            errors = json.loads(invalid.read_bytes()).get("errors", [])
            if any("context length" in str(e) and "65536" in str(e) for e in errors):
                return "retry_context", pending
        if model == "Ora-BF16" and "not enough remaining context for the observation" in reason:
            return "retry_context", pending
        return "manual", pending
    if path.exists() or path.is_symlink():
        raise ValueError(f"partial episode {path.name}")
    return "missing", None


def inspect(root, release):
    for model in MODELS:
        if not (root / model).is_dir():
            raise ValueError(f"missing directory for {model}")
        for seed in range(5):
            for level in range(3):
                for task in range(1, 13):
                    key = f"T{task:02}-L{level}-S{seed}"
                    status, src = classify(root / model / key, model, release)
                    digest = hashlib.sha256(src.read_bytes()).hexdigest() if src else None
                    yield [model, key, status, digest]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("release", type=Path)
    parser.add_argument("--check-plan", type=Path)
    args = parser.parse_args()
    rows = list(inspect(args.root, hashlib.sha256(args.release.read_bytes()).hexdigest()))
    if args.check_plan and json.loads(args.check_plan.read_bytes()) != rows:
        raise ValueError("original plan or evidence changed")
    for model in MODELS:
        print(model, dict(Counter(row[2] for row in rows if row[0] == model)))
    print("total", dict(Counter(row[2] for row in rows)))


if __name__ == "__main__":
    main()
