"""Recheck six local build records with writers stopped. No images are run.
停止写入后核验六份本地构建记录，不执行镜像。
"""
import argparse
import os
from pathlib import Path
import re
import stat
import tempfile

from distribution.constellation import inventory
from distribution.forge import catalog, record
from distribution.indicator import link
from distribution.pc import disk
from distribution.pc.disk import require


# Resolve from the lab recipe, never from the saved JSON.
# 只按实验配方解析预期计划，不从保存的 JSON 读取选项或路径。
SELECTIONS = {
    "desktop": ("full", "qemu-x86_64", "desktop", "panel"),
    "server": ("full", "qemu-x86_64", "server", "none"),
    "collector": ("edge", "qemu-x86_64", "collector", "none"),
    "indicator": ("micro", "mps2-an385", "indicator", "none"),
    "minimal": ("micro", "mps2-an385", "indicator", "none"),
    "pc": ("full", "x86_64-pc", "desktop", "panel"),
}


def _chunks(path, limit):
    disk.check_directory(path.parent)
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 < info.st_size <= limit
            and not getattr(info, "st_file_attributes", 0) & 0x400, "invalid bundle file")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(path, flags | getattr(os, "O_NONBLOCK", 0)), "rb") as stream:
        require(os.path.samestat(info, os.fstat(stream.fileno())), "changed bundle file")
        left = info.st_size
        while left:
            block = stream.read(min(left, 1 << 20))
            require(block, "truncated bundle file")
            left -= len(block)
            yield block
        require(not stream.read(1), "bundle file grew")


def _stage(source, target, limit):
    with target.open("xb") as stream:
        for block in _chunks(source, limit):
            stream.write(block)


def verify(lab: Path, pc: Path, revision: str):
    require(type(revision) is str and re.fullmatch("[0-9a-f]{40}", revision),
            "expected full source revision")
    for path in (lab, pc):
        require(path.is_absolute() and not path.drive.startswith("\\\\") and ".." not in path.parts,
                "expected absolute local path")
    require(pc.name == record.PC_IMAGE, "unexpected PC image name")
    require(b"".join(_chunks(lab / "source.txt", 41)) == (revision + "\n").encode("ascii"),
            "source revision mismatch")
    plans = lab / "plans"
    disk.check_directory(plans)
    missing = {name + ".json" for name in SELECTIONS}
    with os.scandir(plans) as entries:
        for entry in entries:
            require(entry.name in missing, "unexpected build record")
            missing.remove(entry.name)
    require(not missing, "missing build record")

    for name, selection in SELECTIONS.items():
        omit = ("diagnostics",) if name == "minimal" else ()
        plan = catalog.resolve(*selection, omit=omit)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            _stage(plans / (name + ".json"), root / record.MANIFEST, 65536)
            for filename in record.OUTPUTS[(plan["target"], plan["role"])]:
                if filename == record.PC_IMAGE:
                    source, limit = pc, disk.SECTORS * disk.SECTOR
                elif filename == record.FIRMWARE:
                    source, limit = lab / name / filename, link.MAX_ELF
                else:
                    source, limit = lab / "images" / filename, inventory.LIMIT
                _stage(source, root / filename, limit)
            record.verify(root, revision, plan)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("lab", type=Path)
    parser.add_argument("pc", type=Path)
    parser.add_argument("--revision", action="append", required=True)
    args = parser.parse_args(argv)
    if len(args.revision) != 1:
        parser.error("specify --revision exactly once")
    try:
        verify(args.lab, args.pc, args.revision[0])
    except (OSError, RuntimeError, ValueError):
        parser.error("bundle verification failed / 构建记录核验失败")
    print("PASS 6 build records / 6 份构建记录通过核验")


if __name__ == "__main__":
    main()
