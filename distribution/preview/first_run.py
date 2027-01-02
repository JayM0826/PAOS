"""Private candidate acceptance on Linux / Linux 私有候选包首次使用验收。"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from distribution.preview import release_check as rc

FILES = {"bundle/" + name for name in rc.BASE | rc.EXTRA | {"SHA256SUMS"}}
DIRS = {str(p) for name in FILES for p in Path(name).parents if str(p) != "."}


def unpack(stream, dest, digest):
    # Only process a separately trusted archive, never follow archive links.
    # 仅处理独立核验的包，不跟随归档链接。
    if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
        raise ValueError("archive digest mismatch")
    stream.seek(0)
    remaining = 768 << 20
    seen = set()
    with tarfile.open(fileobj=stream, mode="r|gz") as archive:
        for item in archive:
            name = item.name
            if name in seen:
                raise ValueError("duplicate member")
            seen.add(name)
            if item.isdir() and name in DIRS:
                continue
            if name not in FILES or not item.isfile() or not 0 < item.size <= remaining:
                raise ValueError("invalid archive member")
            remaining -= item.size
            path = dest / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with archive.extractfile(item) as source, path.open("xb") as target:
                shutil.copyfileobj(source, target)
    if not FILES <= seen:
        raise ValueError("incomplete current preview")


def accept(args):
    if not sys.platform.startswith("linux") or os.geteuid() == 0:
        raise ValueError("use a non-root Linux account")
    with tempfile.TemporaryDirectory(prefix="paos454-") as tmp:
        root = Path(tmp).resolve()
        with args.archive.open("rb") as stream:
            unpack(stream, root, args.sha256)
        bundle = root / "bundle"
        evidence = rc.check(bundle, args.boot_sha256)
        home = root / "fresh home"
        home.mkdir()
        env = dict(PATH="/usr/bin:/bin", HOME=str(home), LC_ALL="C.UTF-8", TMPDIR=str(root))

        def run(cwd, *cmd):
            return subprocess.run(["/usr/bin/python3", "-IB", *cmd], cwd=cwd, env=env,
                                  check=True, timeout=300, stdout=subprocess.PIPE, text=True).stdout

        run(bundle, "sdk/launch453.py", "--check")
        project = home / "developer tools"
        run(bundle, "sdk/install453.py", str(project))
        # Make accidental dependencies on the original bundle visible.
        # 移开原包，检查独立工具是否仍可用。
        bundle.rename(root / "offline")
        info = json.loads(run(project, "sdk/paos.py", "inspect", "examples/monitor.paos"))
        run(project, "sdk/paos.py", "new", "snapshot")
        if info["id"] != "org.example.monitor" or not (project / "snapshot/main.rs").is_file():
            raise ValueError("unexpected SDK result")
        return dict(evidence, archive_sha256=args.sha256, headless_boot=True,
                    external_project=True, scope="private-clean-home")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--boot-sha256", required=True)
    print(json.dumps(accept(parser.parse_args())))
