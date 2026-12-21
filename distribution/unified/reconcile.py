"""Read-only host diagnosis. No replay authority. / 宿主只读诊断，不授权重放。"""
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import sys


_SIZE = 32 << 20
_ROLES = ("desktop", "edge")


def _require(ok):
    if not ok:
        raise ValueError("unavailable")


def _pair(items, length):
    return (type(items) is dict and items.keys() == set(_ROLES)
            and all(type(v) is str and re.fullmatch("[0-9a-f]{%d}" % length, v)
                    for v in items.values()) and items["desktop"] != items["edge"])


def _record(raw, marker):
    if raw is None:
        return None
    _require(type(raw) is bytes and 0 < len(raw) <= (64 if marker else 2048))
    obj = json.loads(raw)
    _require(type(obj) is dict and (json.dumps(obj, sort_keys=True) + "\n").encode("ascii") == raw)
    if marker:
        _require(obj.keys() == {"boot"} and type(obj["boot"]) is int and 1 <= obj["boot"] <= 32)
    else:
        # A final checkpoint at boot 32 can be inspected even though run.prior
        # refuses boot 33. / 第 32 次检查点仍可核对，启动器拒绝第 33 次启动。
        _require(obj.keys() == {"build", "boots", "completed", "allowed", "devices", "pins"}
                 and type(obj["build"]) is str and re.fullmatch("[0-9a-f]{64}", obj["build"])
                 and type(obj["boots"]) is int and 1 <= obj["boots"] <= 32
                 and type(obj["completed"]) is int and obj["boots"] <= obj["completed"] <= 512
                 and type(obj["allowed"]) is bool and _pair(obj["devices"], 16)
                 and _pair(obj["pins"], 64))
    return obj


def _classify(pin, pending, checkpoint, staged, digests):
    """Only fixed labels escape. / 对外仅返回预定义状态。"""
    if not _pair(digests, 64):
        return "invalid_volumes"
    records = []
    for name, raw in (("pending", pending), ("checkpoint", checkpoint), ("next", staged)):
        try:
            records.append(_record(raw, name == "pending"))
        except (ValueError, RecursionError):
            return "invalid_" + name
    marker, current, candidate = records
    if any(obj and obj["build"] != pin for obj in (current, candidate)):
        return "build_mismatch"
    if not marker:
        if candidate:
            return "orphan_next"
        if not current:
            return "no_checkpoint"
        return "checkpoint_match" if current["pins"] == digests else "checkpoint_mismatch"

    boot = marker["boot"]
    old = current["boots"] if current else 0
    if old == boot and not candidate:
        return "pending_published" if current["pins"] == digests else "pending_mismatch"
    if boot != old + 1:
        return "inconsistent"
    if not candidate:
        if not current:
            return "pending_initial"
        return "pending_unchanged" if current["pins"] == digests else "pending_changed"
    if candidate["boots"] != boot:
        return "inconsistent"
    if current and (current["devices"] != candidate["devices"]
                    or current["completed"] >= candidate["completed"]
                    or set(current["pins"].values()) & set(candidate["pins"].values())):
        return "inconsistent"
    return "pending_staged" if candidate["pins"] == digests else "pending_mismatch"


def _stamp(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _open(stack, parent, name, *, directory=False, optional=False):
    """Keep descriptors and recheck the names before releasing any locks.
    保留描述符，所有锁释放前再次核对路径。
    """
    import fcntl

    def lookup():
        try:
            return os.stat(name, dir_fd=parent, follow_symlinks=False)
        except FileNotFoundError:
            if not optional:
                raise
            return None

    info = lookup()
    if info is None:
        return None, lambda: lookup() is None
    expected = stat.S_IFDIR | 0o700 if directory else stat.S_IFREG | 0o600
    _require(info.st_uid == os.geteuid() and info.st_mode == expected
             and (directory or info.st_nlink == 1))
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY | os.O_NOATIME
    fd = os.open(name, flags | (os.O_DIRECTORY if directory else 0), dir_fd=parent)
    stack.callback(os.close, fd)
    fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
    original = _stamp(info)
    _require(_stamp(os.fstat(fd)) == original)

    def unchanged():
        final = lookup()
        return final is not None and _stamp(final) == original == _stamp(os.fstat(fd))

    return fd, unchanged


def _digest(stream):
    h = sha256()
    for _ in range(_SIZE >> 20):
        part = stream.read(1 << 20)
        _require(len(part) == 1 << 20)
        h.update(part)
    _require(not stream.read(1))
    return h.hexdigest()


def _exists(name, parent=None):
    try:
        os.stat(name, dir_fd=parent, follow_symlinks=False)
    except FileNotFoundError:
        return False
    return True


def _scope(root):
    # Mirror provision._parent(root / "volumes") without importing its external
    # dependencies. / 与配发路径边界一致，诊断仅需标准库。
    _require(not root.is_relative_to(Path(__file__).resolve().parents[2]))
    _require(not any(_exists(folder / name) for folder in (root, *root.parents)
                     for name in (".git", "manifest.json", "paos-live-x86_64.img")))
    _require(not any(_exists(root / name) for name in
                     ("vault.json", "identity.json", "peer.key", "desktop.img", "edge.img")))


def _inspect(root, pin):
    _require(sys.platform == "linux" and os.geteuid() != 0 and isinstance(root, Path)
             and root.is_absolute() and root.resolve(strict=True) == root
             and type(pin) is str and re.fullmatch("[a-f0-9]{64}", pin))
    _scope(root)
    with ExitStack() as stack:
        checks = []

        def acquire(parent, name, **options):
            fd, check = _open(stack, parent, name, **options)
            checks.append(check)
            return fd

        folder = acquire(None, root, directory=True)
        lock = acquire(folder, "lock")
        _require(os.fstat(lock).st_size == 0)
        metadata = []
        for name in ("pending", "checkpoint.json", "next"):
            fd = acquire(folder, name, optional=True)
            if fd is None:
                metadata.append(None)
            else:
                size = os.fstat(fd).st_size
                _require(size <= 2048)
                raw = os.pread(fd, size + 1, 0)
                _require(len(raw) == size)
                metadata.append(raw)

        volumes = acquire(folder, "volumes", directory=True)
        with os.scandir(volumes) as entries:
            expected = {role + ".img" for role in _ROLES}
            for entry in entries:
                _require(entry.name in expected)
                expected.remove(entry.name)
            _require(not expected)
        images = {role: acquire(volumes, role + ".img") for role in _ROLES}
        digests = {}
        for role, fd in images.items():
            _require(os.fstat(fd).st_size == _SIZE)
            with os.fdopen(fd, "rb", closefd=False) as stream:
                digests[role] = _digest(stream)
        state = _classify(pin, *metadata, digests)
        if state in ("checkpoint_match", "no_checkpoint"):
            current = _record(metadata[1], False)
            next_boot = current["boots"] + 1 if current else 1
            if _exists(f"launch-{next_boot:02d}", folder):
                state = "orphan_launch"
        _scope(root)
        _require(all(check() for check in checks) and root.resolve(strict=True) == root)
        return state


def diagnose(root: Path, pin: str) -> dict:
    """Read an idle pair without initiating a launch. / 只读检查空闲卷对，不启动系统。"""
    try:
        state = _inspect(root, pin)
    except BlockingIOError:
        state = "busy"
    except (OSError, ValueError, TypeError, RuntimeError, OverflowError):
        state = "unavailable"
    return {"state": state, "automatic_retry": False}


def main():
    # Avoid argparse echoing unexpected arguments or private paths.
    # 不回显意外参数或私有路径。
    if len(sys.argv) != 3:
        print("Usage / 用法: python3 -B -m distribution.unified.reconcile ROOT BUILD_SHA256")
        return 2
    report = diagnose(Path(sys.argv[1]), sys.argv[2])
    print(json.dumps(report, sort_keys=True))
    return 0 if report["state"] == "checkpoint_match" else 1


if __name__ == "__main__":
    sys.exit(main())
