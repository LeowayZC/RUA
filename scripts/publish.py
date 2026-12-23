"""Mirror a verified main commit and both pinned modules to one Linux host."""
from pathlib import Path
import re
import shlex
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MODULES = ("Fast-RUA", "PyRUA-Lean")


def git(*args, cwd=ROOT):
    return subprocess.check_output(["git", *args], cwd=cwd, text=True).strip()


def pack(path, revision, output):
    # Enumerate only this tree. Works even if the module has shallow history.
    objects = {revision, git("rev-parse", revision + "^{tree}", cwd=path)}
    for row in git("ls-tree", "-rt", revision, cwd=path).splitlines():
        mode, kind, oid = row.split("\t", 1)[0].split()
        if kind in ("tree", "blob"):
            objects.add(oid)
    with output.open("wb") as stream:
        subprocess.run(["git", "pack-objects", "--stdout"], cwd=path,
                       input=("\n".join(sorted(objects)) + "\n").encode(),
                       stdout=stream, check=True)


def snapshot(revisions, archive):
    with tarfile.open(archive, "w") as tar:
        for index, (name, revision) in enumerate(revisions.items()):
            file = archive.parent / f"{index}.pack"
            pack(ROOT / name, revision, file)
            tar.add(file, arcname=file.name)


def main():
    cfg = ROOT / ".private/ssh_config"
    if not cfg.is_file():
        raise SystemExit("Configure .private/ssh_config first. See docs/sync.md.")
    base = (ROOT / ".private/release-root").read_text().strip()
    if not re.fullmatch(r"(/[\w-]+)+/rua_sync", base):
        raise SystemExit("Choose a dedicated absolute path ending in /rua_sync.")
    if git("branch", "--show-current") != "main" or git("status", "--porcelain"):
        raise SystemExit("Publish only from a clean main checkout.")
    subprocess.run(["git", "fetch", "--no-recurse-submodules", "origin", "main"],
                   cwd=ROOT, check=True)
    head = git("rev-parse", "HEAD")
    if head != git("rev-parse", "FETCH_HEAD") or head != git("rev-parse", "origin/main"):
        raise SystemExit("Local main differs from GitHub. Reconcile first.")
    revisions = {".": head}
    for name in MODULES:
        revisions[name] = git("rev-parse", head + ":" + name)
        if git("rev-parse", "HEAD", cwd=ROOT / name) != revisions[name]:
            raise SystemExit(f"Unexpected revision for {name}")
    ssh = ["ssh", "-F", str(cfg), "-o", "BatchMode=yes", "-o", "ForwardAgent=no",
           "-o", "StrictHostKeyChecking=yes", "-o", "ConnectTimeout=12", "rua-release"]
    read = 'if [ -L "$1/current" ]; then readlink "$1/current"; else echo none; fi'
    previous = subprocess.check_output(
        [*ssh, shlex.join(["bash", "-ec", read, "read", base])], text=True).strip()
    if previous != "none":
        if not re.fullmatch(r"releases/[0-9a-f]{40}", previous):
            raise SystemExit("Unexpected destination. Inspect current first.")
        subprocess.run(["git", "merge-base", "--is-ancestor", previous.split("/")[1], head],
                       cwd=ROOT, check=True)
    script = (ROOT / "scripts/install-release.sh").read_text()
    command = shlex.join(["bash", "-c", script, "install", base, previous, *revisions.values()])
    if previous == "releases/" + head:
        subprocess.run([*ssh, command], stdin=subprocess.DEVNULL, check=True)
        return
    with tempfile.TemporaryDirectory() as directory:
        archive = Path(directory) / "release.tar"
        snapshot(revisions, archive)
        with archive.open("rb") as data:
            subprocess.run([*ssh, command], stdin=data, check=True)


if __name__ == "__main__":
    main()
