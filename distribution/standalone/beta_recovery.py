"""Restore only the stopped synthetic work disk to a new private regular file.
Only the independent disk and report digests and internal consistency are checked.
No USB image or execution provenance is verified here.
仅将已停机的合成 work 仿真盘恢复到新建私有普通文件。
仅核对独立保管的磁盘与报告摘要和内部一致性，不核验 USB 镜像或运行来源。
"""
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import sys

from distribution.constellation.machines import require
from distribution.unified import pc_preflight as pc, userfs
from . import beta_probe, disk
from .import_document import _canonical, _log


def _source(stack, path, checks, size=None):
    import fcntl

    info = path.lstat()
    mode = stat.S_IFDIR | 0o700 if size is None else stat.S_IFREG | 0o600
    require(info.st_mode == mode and info.st_uid == os.geteuid(), "private evidence required")
    if size is not None:
        require(info.st_nlink == 1 and 0 < info.st_size <= size, "invalid source")
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOATIME | os.O_NOCTTY
    fd = os.open(path, flags | (os.O_DIRECTORY if size is None else 0))
    stack.callback(os.close, fd)
    fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
    stamp = pc._stamp(info)
    require(pc._stamp(os.fstat(fd)) == stamp, "changed evidence")
    checks.append((path, fd, stamp))
    if size is None:
        return fd
    fcntl.lockf(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
    raw = os.pread(fd, size + 1, 0)
    require(len(raw) == info.st_size, "incomplete evidence")
    return raw


def _stable(checks):
    for path, fd, stamp in checks:
        require(pc._stamp(path.lstat()) == pc._stamp(os.fstat(fd)) == stamp, "changed evidence")


def _load(stack, root, pin, report_pin, checks):
    folder = _source(stack, root, checks)
    required = {"local.img", "report.json", "save", "open"}
    with os.scandir(folder) as entries:
        for item in entries:
            require(item.name in required, "unexpected evidence")
            required.remove(item.name)
    require(not required, "missing evidence")
    image = _source(stack, root / "local.img", checks, disk.SIZE)
    require(len(image) == disk.SIZE and sha256(image).hexdigest() == pin, "wrong snapshot")
    require(disk.decode_folders(image) == {"root": {}, "work": {"demo": "hello 42"}},
            "unexpected disk contents")
    raw = _source(stack, root / "report.json", checks, 4096)
    require(sha256(raw).hexdigest() == report_pin, "wrong report")
    report = json.loads(raw)
    require(type(report) is dict and pc._digest(report.get("sha256")), "invalid image digest")
    boots = []
    for action, steps, frames in (("save", beta_probe.SAVE, 3), ("open", beta_probe.OPEN, 2)):
        boot = root / action
        boot_fd = _source(stack, boot, checks)
        # Screens are optional and never opened. Reject partial or foreign entries.
        # 画面可选且不读取。拒绝未完成或外来文件。
        screens = {"000-ready.png", *(f"{i:03d}-desk.png" for i in range(1, len(steps)+1))}
        with os.scandir(boot_fd) as entries:
            for item in entries:
                if item.name not in ("guest.log", "io.json"):
                    require(item.name in screens, "unexpected boot entry")
                    info = item.stat(follow_symlinks=False)
                    require(info.st_mode == stat.S_IFREG | 0o600 and info.st_uid == os.geteuid()
                            and info.st_nlink == 1, "invalid frame")
        data = _source(stack, boot / "io.json", checks, 2048)
        record = json.loads(data)
        require(type(record) is dict, "invalid counters")
        counts = {}
        for field in ("usb_read_bytes", "disk_read_bytes", "disk_write_bytes"):
            value = record.get(field)
            zero = action == "open" and field == "disk_write_bytes"
            require(type(value) is int and (value == 0 if zero else 0 < value < 2**63),
                    "unexpected disk activity")
            counts[field] = value
        expected = dict(action=action, keys_sent=len(steps)+1, guest_poweroff=True,
                        frames_checked=frames, disk_sha256=pin, usb_write_bytes=0, **counts)
        require(data == _canonical(expected), "invalid boot")
        _log(_source(stack, boot / "guest.log", checks, 2048), steps)
        boots.append(expected)
    expected = dict(schema=beta_probe.SCHEMA, environment="qemu",
                    initial_sha256=sha256(disk.seed()).hexdigest(), sha256=report["sha256"],
                    boots=boots, physical_evidence="not_run", activation_allowed=False)
    require(raw == _canonical(expected), "unsettled probe")
    _stable(checks)
    return image


def _publish(directory, name, raw, checks):
    # Never reuse an interrupted stage. Inspect it separately after any failure.
    # 不复用中断的暂存文件。失败后留待独立核查。
    stage = "." + name + ".pending"
    flags = os.O_EXCL | os.O_CREAT | os.O_NOFOLLOW | os.O_WRONLY
    with os.fdopen(os.open(stage, flags, 0o600, dir_fd=directory), "wb") as out:
        require(out.write(raw) == len(raw), "short write")
        out.flush()
        os.fsync(out.fileno())
        info = os.fstat(out.fileno())
    require(info.st_uid == os.geteuid() and info.st_mode == stat.S_IFREG | 0o600
            and info.st_nlink == 1 and info.st_size == disk.SIZE, "invalid stage")
    fd = os.open(stage, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    try:
        require(pc._stamp(os.fstat(fd)) == pc._stamp(info)
                and os.pread(fd, disk.SIZE + 1, 0) == raw, "readback failed")
        _stable(checks)
        current = os.stat(stage, dir_fd=directory, follow_symlinks=False)
        require(pc._stamp(current) == pc._stamp(info), "stage changed")
        userfs._move(directory, stage, directory, name)
        os.fsync(directory)
        published = os.stat(name, dir_fd=directory, follow_symlinks=False)
        require(os.path.samestat(info, published) and published.st_nlink == 1
                and os.pread(fd, disk.SIZE + 1, 0) == raw, "publication uncertain")
    finally:
        os.close(fd)


def restore(evidence, destination, pin, report_pin, *, approve=False):
    """Requires trusted exclusive control of both directories. / 须由可信操作者独占两个目录。"""
    require(approve is True and pc._digest(pin) and pc._digest(report_pin),
            "explicit approval and both digests required")
    root = pc._root(evidence)
    target = Path(destination)
    require(str(target) == os.fspath(destination) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}\.img", target.name)
            and not target.is_relative_to(root) and not root.is_relative_to(pc.build.ROOT)
            and not target.is_relative_to(pc.build.ROOT), "independent destination required")
    parent = pc._root(target.parent)
    reserved = (".git", "manifest.json", "volumes", "checkpoint.json", ".paos-userfs",
                "pending", "failure.json", "report.json", "local.img", pc.build.IMAGE,
                ".incomplete", "next", "cutover.json", "desktop.img", "edge.img")
    require(target.name not in reserved and not any(
        os.path.lexists(folder / name) for folder in target.parents for name in reserved),
        "reserved destination")
    with ExitStack() as stack:
        import fcntl
        info = parent.lstat()
        userfs._private(info, True)
        directory = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        stack.callback(os.close, directory)
        fcntl.flock(directory, fcntl.LOCK_EX | fcntl.LOCK_NB)
        require(os.path.samestat(info, os.fstat(directory)) and not os.path.lexists(target),
                "new output required")
        checks = []
        raw = _load(stack, root, pin, report_pin, checks)
        _publish(directory, target.name, raw, checks)
        require(os.path.samestat(info, parent.lstat()), "destination changed")
        _stable(checks)
    return dict(result="restored", disk_sha256=pin, report_sha256=report_pin, bytes=len(raw),
                physical_evidence="not_run", activation_allowed=False)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    try:
        require(len(args) == 7 and args[2] == "--sha256" and args[4] == "--report-sha256"
                and args[6] == "--approve-restore",
                "invalid arguments")
        report = restore(args[0], args[1], args[3], args[5], approve=True)
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, OverflowError):
        print("Recovery stopped. Preserve evidence. / 恢复停止，请保留现场。", file=sys.stderr)
        return 1
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
