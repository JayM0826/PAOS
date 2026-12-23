"""Read-only host diagnosis. No replay authority. / 宿主只读诊断，不授权重放。"""
from contextlib import ExitStack, contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import sys


_SIZE = 32 << 20
_ROLES = ("desktop", "edge")
_ENDURANCE = 49


def _require(ok):
    if not ok:
        raise ValueError("unavailable")


def _pair(items, length):
    return (type(items) is dict and items.keys() == set(_ROLES)
            and all(type(v) is str and re.fullmatch("[0-9a-f]{%d}" % length, v)
                    for v in items.values()) and items["desktop"] != items["edge"])


def _record(raw, marker, *, workspace=False):
    if raw is None:
        return None
    _require(type(raw) is bytes and 0 < len(raw) <= (64 if marker else 2048))
    obj = json.loads(raw.decode("ascii"))
    _require(type(obj) is dict and (json.dumps(obj, sort_keys=True) + "\n").encode("ascii") == raw)
    if marker:
        _require(obj.keys() == {"boot"} and type(obj["boot"]) is int and 1 <= obj["boot"] <= 32)
    else:
        # A final checkpoint at boot 32 can be inspected even though run.prior
        # refuses boot 33. / 第 32 次检查点仍可核对，启动器拒绝第 33 次启动。
        fields = {"build", "boots", "completed", "allowed", "devices", "pins"}
        if workspace:
            fields.add("workspace")
            _require(obj.get("allowed") is False and type(obj.get("workspace")) is str
                     and re.fullmatch("[a-f0-9]{64}", obj["workspace"]))
        _require(obj.keys() == fields
                 and type(obj["build"]) is str and re.fullmatch("[0-9a-f]{64}", obj["build"])
                 and type(obj["boots"]) is int and 1 <= obj["boots"] <= 32
                 and type(obj["completed"]) is int and (0 if workspace else obj["boots"]) <= obj["completed"] <= 512
                 and type(obj["allowed"]) is bool and _pair(obj["devices"], 16)
                 and _pair(obj["pins"], 64))
    return obj


def _possible(record):
    # One or two completions per ordinary launch. Only a fresh pair can run
    # endurance. Only smoke ends revoked after two tasks.
    # 常规启动完成一或两项，长测仅限首次，只有两项的冒烟测试以撤权结束。
    boots, completed = record["boots"], record["completed"]
    # Revocation needs at least one two-task launch in the ordinary suffix.
    # 撤权时，常规启动序列中至少有一次完成了两项。
    minimum = boots if record["allowed"] else boots + 1
    return (minimum <= completed <= 2 * boots
            or _ENDURANCE + minimum - 1 <= completed <= _ENDURANCE + 2 * (boots - 1))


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
    if any(obj and not _possible(obj) for obj in (current, candidate)):
        return "inconsistent"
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
    if current:
        step = candidate["completed"] - current["completed"]
        if (current["devices"] != candidate["devices"]
                or step not in ((1, 2) if candidate["allowed"] else (2,))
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


def _parent(stack, root, checks):
    # Pin each path component without following even intermediate symlinks.
    # 逐层固定路径，连中间目录的符号链接也不跟随。
    _require(root.anchor == "/" and root.name and ".." not in root.parts
             and not root.is_relative_to(Path(__file__).resolve().parents[2]))
    parent = None
    for name in root.parts[:-1]:
        fd = os.open(name, os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
        stack.callback(os.close, fd)

        def unchanged(parent=parent, name=name, fd=fd):
            return os.path.samestat(os.fstat(fd), os.stat(name, dir_fd=parent, follow_symlinks=False))

        checks.append(unchanged)
        checks.append(lambda fd=fd: _outside_bundle(fd))
        parent = fd
    return parent


def _outside_bundle(folder):
    return not any(_exists(name, folder) for name in (".git", "manifest.json", "paos-live-x86_64.img"))


def _orphan_launch(folder, boots):
    # Missing past evidence is handled by continuity. Detect any future launch,
    # even across a gap. / 历史缺失由连续性核验处理，跳号的后续启动也算遗留。
    past = {f"launch-{n:02d}" for n in range(1, boots + 1)}
    with os.scandir(folder) as entries:
        for index, entry in enumerate(entries):
            _require(index < 128)
            name = entry.name
            if name.casefold().startswith("launch-"):
                if name not in past:
                    return True
                _require(entry.is_dir(follow_symlinks=False))
            elif name.casefold() in ("pending", "next", "checkpoint.json", "lock", "volumes"):
                _require(name == name.casefold())
    return False


def _desk_checkpoint(root, folder, acquire, raw, pin, state, digests):
    """Only settled evidence can explain non-scripted counts. / 仅用已发布证据核对特殊计数。"""
    from . import run

    workspace = state == "invalid_checkpoint"
    try:
        current = _record(raw, False, workspace=workspace)
    except (ValueError, RecursionError):
        return state, None
    if current["build"] != pin:
        return "build_mismatch", None
    boots = current["boots"]
    if not workspace and (current["allowed"] or boots != current["completed"] or boots not in (1, 2)):
        return state, None
    # Reopen is possible only after a verified save on the previous boot.
    # 重开笔记必须先核对上次启动的保存证据。
    kind = "note"
    for boot in ([boots] if workspace else range(1, boots + 1)):
        launch = acquire(folder, f"launch-{boot:02d}", directory=True)
        fd = acquire(launch, "evidence.json")
        size = os.fstat(fd).st_size
        _require(0 < size <= 4096)
        evidence = os.pread(fd, size + 1, 0)
        _require(len(evidence) == size)
        if not workspace and boot == 1:
            fields = json.loads(evidence)
            _require(type(fields) is dict)
            if fields.get("mode") == "save-file":
                kind = "file"
        expected = current if workspace else dict(current, boots=boot, completed=boot)
        run._evidence(root, expected, workspace=workspace, raw=evidence,
                      mode=("save-" if boot == 1 else "reopen-") + kind)
    return ("checkpoint_match" if current["pins"] == digests else "checkpoint_mismatch"), current


@contextmanager
def locked_diagnosis(root: Path, pin: str):
    """Keep locks through a joint check. Discard results on any failed exit.
    联验时持锁，退出复检失败则丢弃全部结果。
    """
    _require(sys.platform == "linux" and os.geteuid() != 0 and isinstance(root, Path)
             and type(pin) is str and re.fullmatch("[a-f0-9]{64}", pin))
    with ExitStack() as stack:
        checks = []

        def acquire(parent, name, **options):
            fd, check = _open(stack, parent, name, **options)
            checks.append(check)
            return fd

        folder = acquire(_parent(stack, root, checks), root.name, directory=True)
        checks.append(lambda: _outside_bundle(folder) and not any(
            _exists(name, folder) for name in ("vault.json", "identity.json", "peer.key",
                                              "desktop.img", "edge.img", "demo-final.json", "cutover.json")))
        _require(all(check() for check in checks))
        lock = acquire(folder, "lock")
        _require(os.fstat(lock).st_size == 0)
        metadata = []
        for name in ("pending", "checkpoint.json", "next"):
            fd = acquire(folder, name, optional=True)
            if fd is None:
                metadata.append(None)
            else:
                size = os.fstat(fd).st_size
                # Oversize records get the corresponding invalid_* state.
                # 超长记录按文件分类，读取量仍受限。
                raw = os.pread(fd, min(size + 1, 2049), 0)
                _require(len(raw) == min(size, 2049))
                metadata.append(raw)

        if metadata[1] is not None:
            retired = "retired-" + sha256(metadata[1]).hexdigest()
            checks.append(lambda: not _exists(retired, folder))
            _require(checks[-1]())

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
        if (state in ("invalid_checkpoint", "inconsistent") and metadata[0] is None
                and metadata[2] is None and metadata[1] is not None):
            state, current = _desk_checkpoint(root, folder, acquire, metadata[1], pin, state, digests)
        elif state in ("checkpoint_match", "no_checkpoint"):
            current = _record(metadata[1], False)
        if state in ("checkpoint_match", "no_checkpoint"):
            if _orphan_launch(folder, current["boots"] if current else 0):
                state = "orphan_launch"
        _require(all(check() for check in checks))
        yield {"state": state, "automatic_retry": False}
        _require(all(check() for check in checks))


def diagnose(root: Path, pin: str) -> dict:
    """Read an idle pair without initiating a launch. / 只读检查空闲卷对，不启动系统。"""
    try:
        with locked_diagnosis(root, pin) as report:
            return report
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
