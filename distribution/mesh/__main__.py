"""One live exchange or a read-only replay. / 单次实测或只读复核。"""
import argparse
from pathlib import Path
import sys

from distribution.constellation import four, machines
from . import evidence, fleet


def verify(images, elf, folder, *, offline):
    if not offline:
        evidence.prepare(images, elf, folder)
        identity = four.inputs(images, elf)
        transcript, outcome = fleet.run(images, elf)
        machines.require(identity == four.inputs(images, elf), "changed inputs")
        saved = evidence.save(images, elf, folder, transcript, outcome, expected_inputs=identity)
        machines.require((saved["images_sha256"], saved["elf_sha256"]) == identity,
                         "different recorded inputs")
    checked = evidence.check(images, elf, folder)
    if not offline:
        machines.require(saved == checked, "changed recording")
    return checked


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--check", action="store_true", help="offline consistency only / 只核对记录")
    for name in ("images", "elf", "folder"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        data = verify(args.images, args.elf, args.folder, offline=args.check)
    except Exception as exc:
        # Subprocess errors can contain local paths and command arguments.
        # 子进程异常可能携带本地路径和命令参数。
        print("FAIL mesh", type(exc).__name__, file=sys.stderr)
        return 1
    result = data["outcome"]
    print("PASS mesh", "offline consistency only" if args.check else "live QEMU gateway mTLS",
          result["selected"], data["recomputed"]["reason"], result["ack"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
