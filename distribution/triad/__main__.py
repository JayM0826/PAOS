"""Build and verify one or all three lab profiles. / 构建并核验单个或全部三种实验规格。"""

import argparse
import json
from pathlib import Path
import subprocess
import sys

from .build import build, verify, TARGETS


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("build", "verify"):
        cmd = commands.add_parser(name, allow_abbrev=False)
        cmd.add_argument("out", type=Path)
        cmd.add_argument("--profile", choices=(*TARGETS, "all"),
                         default="all" if name == "build" else None)
        if name == "verify":
            cmd.add_argument("--sha256", help="expected manifest digest / 预期清单摘要")
    args = parser.parse_args(argv)
    try:
        if args.command == "build":
            digest = build(args.out, args.profile)
        else:
            digest = verify(args.out, args.profile, args.sha256)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"triad {args.command}: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"manifest_sha256": digest}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
