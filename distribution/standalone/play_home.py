"""Interactive offline Full Home. Save a document before first shutdown.
离线体验 Full 主界面。首次关机前请保存文档，空卷不允许恢复。
"""
import argparse
from contextlib import ExitStack
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

from distribution.constellation.machines import require
from distribution.pc import boot_test as boot
from distribution.unified import journal, recovery_guest, task_store
from . import core_vm, home_vm, shared_vm


_PIN = "user.paos-home"


def command(fd, disk, variables):
    # No operator-controlled path is interpolated into a QEMU option.
    # QEMU 参数仅使用固定路径及已打开的描述符。
    args = home_vm.command(fd, disk, Path("."))
    qmp = args.index("-qmp")
    del args[qmp:qmp+2]
    args.remove("-no-shutdown")
    args[args.index("-display")+1] = "gtk"
    args[args.index("-serial")+1] = "null"
    prefix = "if=pflash,unit=1,format=raw,file="
    args[args.index(prefix + "./vars.fd")] = prefix + f"/proc/self/fd/{variables}"
    require(args[args.index("-nic")+1] == args[args.index("-monitor")+1] == "none"
            and args.count("-drive") == 4
            and not set(args).intersection(("-qmp", "-netdev", "-kernel", "-append", "-smbios", "-fw_cfg")),
            "unexpected Home machine")
    return args


def _disk(stack, session, sha, fresh):
    if fresh:
        session.mkdir(mode=0o700)
    core_vm._private(session)
    directory = os.open(session, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY)
    stack.callback(os.close, directory)
    if fresh:
        fd = os.open("home.img", os.O_CREAT | os.O_EXCL | os.O_RDWR | os.O_NOFOLLOW,
                     0o600, dir_fd=directory)
    else:
        # Inspect the inode before opening it for I/O. Never activate a device.
        # 先检查文件类型，再打开同一文件读写，避免打开设备。
        handle = os.open("home.img", os.O_PATH | os.O_NOFOLLOW, dir_fd=directory)
        stack.callback(os.close, handle)
        info = os.fstat(handle)
        require(info.st_mode == stat.S_IFREG | 0o600 and info.st_uid == os.geteuid()
                and info.st_nlink == 1 and info.st_size == journal.SIZE, "private Home file required")
        fd = os.open(f"/proc/self/fd/{handle}", os.O_RDWR)
    stack.callback(os.close, fd)
    stack.enter_context(journal._locked(fd))
    require(os.listdir(directory) == ["home.img"], "dedicated session required")
    if fresh:
        os.setxattr(fd, _PIN, sha.encode("ascii"), os.XATTR_CREATE)
        require(os.pwrite(fd, journal.blank(), 0) == journal.SIZE, "short Home write")
        os.fsync(fd)
        os.fsync(directory)
    else:
        require(os.getxattr(fd, _PIN) == sha.encode("ascii"), "different Home image")
        # journal.read would unlock this descriptor before QEMU returns.
        # 保持排他锁直至仿真结束，避免重复加锁后提前释放。
        (generation, data), _ = journal._current(fd)
        task_store.decode(data, generation)
    return fd


def _display():
    env = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "GSETTINGS_BACKEND": "memory"}
    if re.fullmatch(r":[0-9]+(?:\.[0-9]+)?", os.environ.get("DISPLAY", "")):
        env.update(DISPLAY=os.environ["DISPLAY"],
                   XAUTHORITY=os.environ.get("XAUTHORITY", str(Path.home() / ".Xauthority")))
    if os.environ.get("WAYLAND_DISPLAY") and os.environ.get("XDG_RUNTIME_DIR"):
        env.update(WAYLAND_DISPLAY=os.environ["WAYLAND_DISPLAY"], XDG_RUNTIME_DIR=os.environ["XDG_RUNTIME_DIR"])
    require("DISPLAY" in env or "WAYLAND_DISPLAY" in env, "local display required")
    return env


def run(image, session, sha, *, fresh=False):
    require(sys.platform == "linux" and os.geteuid() != 0 and type(fresh) is bool,
            "ordinary Linux user required")
    env = _display()
    with ExitStack() as stack:
        fd = shared_vm._image(stack, image, sha, session, recovery_guest._METER, recovery_guest._PIN)
        vars_file = stack.enter_context(os.fdopen(os.memfd_create("paos-vars"), "w+b"))
        boot.regular(boot.VARS)
        vars_file.write(boot.VARS.read_bytes())
        vars_file.flush()
        disk = _disk(stack, session, sha, fresh)
        variables = vars_file.fileno()
        subprocess.run(command(fd, disk, variables), pass_fds=(fd, disk, variables), check=True,
                       cwd="/", env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("image", type=Path)
    parser.add_argument("session", type=Path)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--fresh", action="store_true", help="new private session only / 仅新建私有会话")
    args = parser.parse_args()
    try:
        run(args.image, args.session, args.sha256, fresh=args.fresh)
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError):
        parser.exit(1, "Home unavailable. Check GTK, OVMF, image pin and private session. "
                    "请检查图形环境、固件、镜像摘要和私有会话。\n")


if __name__ == "__main__":
    main()
