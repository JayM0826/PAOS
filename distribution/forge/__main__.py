"""Select, build and check PAOS experiments. / 选择、构建与核验 PAOS 实验产物。"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from distribution.forge import catalog, record
from distribution.pc.disk import check_directory


ROOT = Path(__file__).resolve().parents[2]


def recipe(plan):
    """Only a resolved catalog entry can choose a builder. No shell fragments."""
    target, role = plan["target"], plan["role"]
    if target == "mps2-an385":
        flags = [] if "diagnostics" in plan["components"] else ["--omit-diagnostics"]
        return "indicator", flags
    if target == "qemu-x86_64":
        return "constellation", ["/inputs/paos", "--role", "edge" if role == "collector" else role]
    if target == "x86_64-pc":
        return "pc", ["/inputs/paos"]
    raise ValueError("unsupported target")


def build(output, revision, plan):
    # Run inside the reviewed, unprivileged builder. ci.sh archives the exact
    # commit and mounts that source read-only. No Git client or network inside.
    # CI 用只读归档提供源码，构建容器内无需 Git 或网络。
    if (sys.platform != "linux" or os.geteuid() == 0 or os.uname().machine != "x86_64"
            or ROOT != Path("/src") or os.environ.get("GITHUB_SHA") != revision):
        raise ValueError("expected the isolated Linux builder and matching source revision")
    if (not output.is_absolute() or ".." in output.parts
            or output == ROOT or ROOT in output.parents):
        raise ValueError("expected a separate absolute output directory")
    check_directory(output)
    if output.resolve(strict=True) != output or any(output.iterdir()):
        raise ValueError("expected an empty output directory")
    group, flags = recipe(plan)
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="paos-forge-") as temp:
        scratch = Path(temp)
        subprocess.run(["bash", f"distribution/{group}/build.sh", temp, *flags],
                       cwd=ROOT, stdin=subprocess.DEVNULL, stdout=sys.stderr, check=True)
        # PC build also produces its internal EFI staging tree and logs.
        # 发布选定文件，最后生成清单。构建中断的目录不可作为完整产物。
        for name in record.OUTPUTS[plan["target"], plan["role"]]:
            source = scratch / name
            if source.is_symlink() or not source.is_file() or source.stat().st_nlink != 1:
                raise ValueError("invalid builder output")
            with source.open("rb") as src, (output / name).open("xb") as dst:
                shutil.copyfileobj(src, dst, 1 << 20)
    record.write(output, revision, plan)
    return record.verify(output, revision, plan)


def main(argv):
    if argv and argv[0] in ("list", "plan"):
        return catalog.main(argv)
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
        epilog="Also available: list, plan / 另支持 list 和 plan")
    parser.add_argument("command", choices=("build", "verify"))
    parser.add_argument("directory", type=Path, metavar="ABS_OUTPUT")
    selectors = ("profile", "target", "role", "ui", "revision")
    for field in selectors:
        parser.add_argument("--" + field, required=True, action="append")
    parser.add_argument("--omit", action="append", default=[])
    args = parser.parse_args(argv)
    values = [getattr(args, name) for name in selectors]
    if any(len(items) != 1 for items in values):
        parser.error("provide each selector once")
    revision = args.revision[0]
    if not re.fullmatch("[0-9a-f]{40}", revision):
        parser.error("expected a full revision")
    try:
        plan = catalog.resolve(*(item[0] for item in values[:-1]), omit=args.omit)
        action = build if args.command == "build" else record.verify
        result = action(args.directory, revision, plan)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main(sys.argv[1:])
