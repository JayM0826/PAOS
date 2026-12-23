"""Import only the stopped two-boot synthetic demo. No application grant.
只导入已停机的双启动合成演示文档，不授予应用权限。
"""
from contextlib import ExitStack
from hashlib import sha256
import json
import os
import re
import stat
import sys

from distribution.constellation.machines import require
from distribution.unified import pc_preflight as pc, userfs
from . import disk, persistent, run


def _canonical(value):
    return (json.dumps(value, sort_keys=True) + "\n").encode("ascii")


def _report(raw, pin, digest):
    report = json.loads(raw)
    require(type(report) is dict and type(report.get("boots")) is list and len(report["boots"]) == 2,
            "missing boot records")
    records = []
    for entry, action, keys in zip(report["boots"], ("save", "open"), (12, 5)):
        require(type(entry) is dict, "invalid boot")
        counts = {}
        for name in ("disk_read_bytes", "disk_write_bytes", "usb_read_bytes"):
            value = entry.get(name)
            require(type(value) is int and 0 <= value < 2**63, "invalid counter")
            if name == "disk_write_bytes" and action == "open":
                require(value == 0, "unexpected write")
            else:
                require(value > 0, "missing disk I/O")
            counts[name] = value
        records.append(dict(action=action, keys_sent=keys, guest_poweroff=True, frames_checked=2,
                            usb_write_bytes=0, disk_sha256=digest, **counts))
    expected = dict(schema="paos.standalone.persistent.v1", environment="qemu", sha256=pin,
                    initial_sha256=sha256(disk.seed()).hexdigest(), boots=records,
                    physical_evidence="not_run", activation_allowed=False)
    require(raw == _canonical(expected), "unexpected report")
    return records


def _log(raw, steps):
    lines = raw.split(b"\n")
    require(len(lines) == len(steps) + 5 and lines[0] == run.INIT, "invalid log")
    match = run.READY.fullmatch(lines[1])
    require(match and int(match[2]) <= int(match[1]) <= run.boot.MEMORY and match[3] == b"1",
            "invalid readiness")
    require(lines[2:] == [b"STANDALONE DESK documents"] * (len(steps)-2) + [
        b"STANDALONE DESK home", b"STANDALONE DESK closed", b"STANDALONE STOP",
        b"PAOS EXIT standalone 0", b""], "incomplete log")


def _load(stack, root, pin):
    import fcntl

    checks = []

    def acquire(path, limit=None):
        info = path.lstat()
        mode = stat.S_IFDIR | 0o700 if limit is None else stat.S_IFREG | 0o600
        require(info.st_uid == os.geteuid() and info.st_mode == mode, "private evidence required")
        if limit is not None:
            require(info.st_nlink == 1 and 0 < info.st_size <= limit, "unexpected evidence file")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOATIME
                     | (os.O_DIRECTORY if limit is None else 0))
        stack.callback(os.close, fd)
        fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        if limit is not None:
            # Also conflict with a cooperative POSIX/OFD writer. / 同时排斥协作式记录写锁。
            fcntl.lockf(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        stamp = pc._stamp(info)
        require(pc._stamp(os.fstat(fd)) == stamp, "changed evidence")
        checks.append((path, fd, stamp))
        if limit is None:
            return fd
        data = os.pread(fd, limit + 1, 0)
        require(len(data) == info.st_size, "short evidence")
        return data

    folder = acquire(root)
    with os.scandir(folder) as entries:
        names = {"save", "open", "local.img", "report.json"}
        for entry in entries:
            require(entry.name in names, "unexpected evidence")
            names.remove(entry.name)
        require(not names, "missing evidence")
    raw = acquire(root / "local.img", disk.SIZE)
    require(len(raw) == disk.SIZE, "invalid disk size")
    records = _report(acquire(root / "report.json", 4096), pin, sha256(raw).hexdigest())
    for record, steps in zip(records, (persistent.SAVE, persistent.OPEN)):
        boot = root / record["action"]
        acquire(boot)
        require(acquire(boot / "io.json", 2048) == _canonical(record), "counter mismatch")
        _log(acquire(boot / "guest.log", 2048), steps)
    files = disk.decode(raw)
    require(files == {"demo": "q"}, "expected synthetic document")
    for path, fd, stamp in checks:
        require(pc._stamp(path.lstat()) == pc._stamp(os.fstat(fd)) == stamp, "evidence changed")
    return files["demo"].encode("ascii")


def import_demo(evidence, destination, pin, *, approve=False):
    require(approve is True and pc._digest(pin), "explicit approval and image digest required")
    root = pc._root(evidence)
    target = userfs.UserFS(destination).root
    require(not target.is_relative_to(root) and not root.is_relative_to(target)
            and not root.is_relative_to(pc.build.ROOT) and not target.is_relative_to(pc.build.ROOT),
            "independent directories required")
    with ExitStack() as stack:
        data = _load(stack, root, pin)
        fs = userfs.UserFS.create(target)
        with fs._locked() as tree:
            tree.write("demo.txt", data, replace=False)
        require(fs.list() == ["demo.txt"] and fs.read("demo.txt") == data, "import mismatch")
    return dict(path="demo.txt", bytes=len(data), app_granted=False)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    try:
        require(len(args) == 5 and args[2] == "--sha256" and args[4] == "--approve-demo",
                "invalid import request")
        result = import_demo(args[0], args[1], args[3], approve=True)
    except (ValueError, TypeError, OSError, RuntimeError, KeyError):
        print("Import denied / 导入拒绝", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
