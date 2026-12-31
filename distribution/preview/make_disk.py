"""Build a private, blank Full application volume on Linux without mounting it.
在 Linux 上离线创建 Full 应用卷，不挂载文件系统，不接受设备。

Use a new path under an owner-only directory. Verify an unused image before
attaching it to a guest. Never use --verify on a mounted or live volume.
在仅所有者可访问的目录内指定新路径。仅在首次启动前验证空卷，不检查运行中的卷。
"""
import argparse
import os
from pathlib import Path
import re
import stat
import subprocess
from tempfile import TemporaryDirectory

SIZE = 256 * 1024**2


def _require(condition):
    if not condition:
        raise ValueError("invalid private preview image")


def _run(*args):
    return subprocess.run(args, env={"LC_ALL": "C", "PATH": "/usr/sbin:/usr/bin"},
                          check=True, capture_output=True, timeout=90).stdout


def _check(image, path, kind, mode, user):
    result = _run("debugfs", "-R", "stat " + path, image).decode("ascii")
    _require(re.search(r"Type:\s+" + kind + r"\s+Mode:\s+0" + mode + r"\s", result)
             and re.search(r"User:\s+" + user + r"\s+Group:\s+" + user + r"\s", result))


def _destination(path):
    path = Path(path).absolute()
    info = path.parent.stat()
    _require(path.resolve() == path and info.st_uid == os.geteuid()
             and not info.st_mode & 0o077 and stat.S_ISDIR(info.st_mode))
    return path


def verify(path):
    """Verify a detached pristine volume. / 核验尚未使用的离线空卷。"""
    path = _destination(path)
    info = path.lstat()
    _require(stat.S_ISREG(info.st_mode) and info.st_size == SIZE and info.st_nlink == 1
             and info.st_uid == os.geteuid() and not info.st_mode & 0o077)
    _run("e2fsck", "-fn", path)
    _require(_run("e2label", path).strip() == b"PAOS420")
    _check(path, "/.paos420", "regular", "600", "0")
    _check(path, "/apps", "directory", "700", "1101")
    _require(_run("debugfs", "-R", "cat /.paos420", path) == b"PAOS420\n")
    entries = _run("debugfs", "-R", "ls -p /apps", path).splitlines()
    _require([e.split(b"/")[5] for e in entries if e] == [b".", b".."])


def create(path):
    """Publish only after fsck and ownership checks. / 检查卷和属主后才发布。"""
    path = _destination(path)
    with TemporaryDirectory(dir=path.parent) as temp:
        image = Path(temp) / "volume"
        marker = Path(temp) / "marker"
        marker.write_bytes(b"PAOS420\n")
        with image.open("xb") as output:
            os.fchmod(output.fileno(), 0o600)
            output.truncate(SIZE)
        _run("mkfs.ext4", "-q", "-L", "PAOS420", "-E", "root_owner=0:0", image)
        # Fixed internal names only. / debugfs 指令不含用户路径。
        subprocess.run(["debugfs", "-w", "-f", "-", "volume"], cwd=temp,
                       env={"LC_ALL": "C", "PATH": "/usr/sbin:/usr/bin"},
                       input=b"""write marker /.paos420
set_inode_field /.paos420 mode 0100600
set_inode_field /.paos420 uid 0
set_inode_field /.paos420 gid 0
mkdir /apps
set_inode_field /apps mode 040700
set_inode_field /apps uid 1101
set_inode_field /apps gid 1101
""", capture_output=True, check=True, timeout=30)
        verify(image)
        with image.open("rb") as data:
            os.fsync(data.fileno())
        os.link(image, path)
    fd = os.open(path.parent, os.O_DIRECTORY | os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    (verify if args.verify else create)(args.path)
    print("PAOS420 verified / 已验证")
