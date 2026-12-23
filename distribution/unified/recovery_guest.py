"""One operation on a premarked QEMU recovery disk. / 预标记 QEMU 恢复盘上的单次操作。"""
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import signal
import stat
import sys

from . import checkpoint, journal, transaction


# Exact reviewed meter.json without a trailing newline. Keep the independent
# digest fixed even if the sample is edited. / 独立核定摘要，样例末尾无换行。
_METER = b'{"api":1,"id":"org.demo.meter","capability":"memory.read","view":"available_mib"}'
_PIN = "aeac766f337a1d57ab41f247b0eeb1d87cff9c2cd7ca4c3cf305170dc5bac635"
_MODES = ("seed", "prepare", "commit", "check", "execute")
_DISK = Path("/dev/vda")
_BLOCK = Path("/sys/block/vda")


def _require(ok):
    if not ok:
        raise ValueError("recovery denied")


def _admit(read_only):
    _require(Path("/standalone-init").is_file() and Path("/role").read_bytes() == b"desktop\n"
             and Path("/sys/class/dmi/id/sys_vendor").read_bytes() == b"QEMU\n")
    info = _DISK.lstat()
    modes = (0o400, 0o600) if read_only else (0o600,)
    _require(stat.S_ISBLK(info.st_mode) and stat.S_IMODE(info.st_mode) in modes
             and info.st_uid == info.st_gid == 1101 and list(_BLOCK.parent.glob("vd*")) == [_BLOCK]
             and (_BLOCK / "device/device").read_bytes() == b"0x0002\n"
             and (_BLOCK / "serial").read_bytes() in (b"paos-recover-240", b"paos-recover-240\n")
             and (_BLOCK / "size").read_bytes() == b"2048\n"
             and (_BLOCK / "ro").read_bytes() in ((b"0\n", b"1\n") if read_only else (b"0\n",))
             and (_BLOCK / "dev").read_bytes() ==
             f"{os.major(info.st_rdev)}:{os.minor(info.st_rdev)}\n".encode("ascii"))
    return info


@contextmanager
def _volume(read_only):
    info = _admit(read_only)
    access = os.O_RDONLY if read_only else os.O_RDWR
    fd = os.open(_DISK, access | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        _require(os.path.samestat(info, os.fstat(fd)) and os.lseek(fd, 0, os.SEEK_END) == journal.SIZE)
        _require(os.pread(fd, len(journal._HEADER), 0) == journal._HEADER)
        yield fd
    finally:
        os.close(fd)


def _cut(target):
    stages = iter(("prepared", "committed"))

    def hook(stage):
        _require(stage == next(stages, None))
        if stage == target:
            # Stay inside the journal commit with the lock held until VM termination.
            # 持锁停在提交过程中，等待宿主终止虚拟机。
            print("PAOS_CUT", target, flush=True)
            while True:
                signal.pause()

    return hook


def _validate(state):
    checkpoint.encode(state)
    task = state["task"]
    generation = {"pending": 1, "uncertain": 2, "cancelled": 2, "done": 3}[task]
    _require(state["app"].encode("ascii") == _METER and state["pin"] == _PIN
             and state["generation"] == generation and state["allowed"] is (task == "pending")
             and state["files"] == {"demo": "after" if task == "cancelled" else "before"})


def _operate(fd, mode):
    _require(mode in _MODES)
    current = transaction.restore(fd)
    if mode == "seed":
        _require(current is None and os.pread(fd, journal.SIZE, 0) == journal.blank())
        state = transaction.initialize(fd, _METER, _PIN, {"demo": "before"})
        _validate(state)
        _require(state["task"] == "pending")
    else:
        _validate(current)
        if mode == "check":
            return current
        _require(current["task"] == "pending")
        if mode in ("prepare", "commit"):
            hook = _cut("prepared" if mode == "prepare" else "committed")
            transaction.revoke(fd, 1, {"demo": "after"}, hook)
            raise ValueError("missing cut")
        state = transaction.execute(fd, 1)
        _validate(state)
        _require(state["identity"] == current["identity"] and state["task"] == "done")
    _require(transaction.restore(fd) == state)
    return state


def _report(state):
    return dict(generation=state["generation"], pin=state["pin"], allowed=state["allowed"],
                task=state["task"], result=state["result"],
                identity_hash=sha256(state["identity"].encode("ascii")).hexdigest(),
                file_hash=sha256(state["files"]["demo"].encode("ascii")).hexdigest())


def main():
    stage = "identity"
    try:
        _require(sys.platform == "linux" and os.geteuid() == os.getegid() == 1101)
        stage = "mode"
        mode = os.environ.get("PAOS_RECOVERY")
        _require(mode in _MODES)
        stage = "disk"
        with _volume(mode == "check") as fd:
            stage = mode
            state = _operate(fd, mode)
            stage = "receipt"
            result = _report(state)
            stage = "close"
    except (Exception, KeyboardInterrupt):
        print("PAOS_RECOVERY_ERROR", stage, flush=True)
        return 1
    print("PAOS_RECOVERY", json.dumps(result, sort_keys=True), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
