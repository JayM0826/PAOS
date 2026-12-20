"""Run a single private delegation and discard guest identities.
运行一次私有委托实验，退出时移除来宾身份。
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from ..triad.build import ROOT, verify
from . import relay


def stage(base, pin, out):
    """Use only the two kernels and Micro from the pinned bundle."""
    digest = verify(base, profile="all", expected_sha256=pin)
    raw = (base / "manifest.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("changed manifest")
    files = json.loads(raw)["artifacts"]
    for name in ("bzImage", "Image", "micro.elf"):
        target = out / name
        with (base / name).open("rb") as src, target.open("xb") as dst:
            shutil.copyfileobj(src, dst)
        if hashlib.sha256(target.read_bytes()).hexdigest() != files[name]["sha256"]:
            raise ValueError("changed input")


def build(part, out):
    subprocess.run(["bash", f"distribution/autonomy/{part}/build.sh", str(out)],
                   check=True, cwd=ROOT, timeout=180, stdout=sys.stderr)


def trial(base, pin):
    start = time.monotonic()
    with TemporaryDirectory(prefix="paos-autonomy-") as temp:
        out = Path(temp)
        stage(base, pin, out)
        build("trust", out)
        build("journal", out)
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(build, role, out) for role in ("full", "edge")]
            for job in jobs:
                job.result()
        ready = time.monotonic()
        with ExitStack() as stack:
            result = relay.exercise(*relay.inputs(stack, out))
        result.update(base_sha256=pin, build_ms=round(1000 * (ready - start)),
                      elapsed_ms=round(1000 * (time.monotonic() - ready)))
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("base", type=Path)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    if sys.platform != "linux" or os.geteuid() == 0:
        parser.error("use an unprivileged Linux account")
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.umask(0o077)
    try:
        result = trial(args.base.absolute(), args.sha256)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print("FAIL autonomy", exc if isinstance(exc, relay.run.Failure)
              else type(exc).__name__, file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
