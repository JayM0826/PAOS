"""One pinned memory app in a disposable guest. / 一次性来宾中的单个固定摘要内存应用。"""
import json
import os
from pathlib import Path
import stat
import sys

from . import app_manifest, app_registry, app_runtime


_STATE = Path("/state")
_IDENTITY = (1101, 1101)


def _require(ok):
    if not ok:
        raise ValueError("guest application denied")


def _read(name, limit):
    # PID 1 copies the two fixed inputs into private tmpfs before dropping privileges.
    # PID 1 在降权前将两份固定输入复制到私有 tmpfs。
    path = _STATE / name
    before = path.lstat()
    _require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_uid == os.geteuid() and stat.S_IMODE(before.st_mode) in (0o400, 0o600)
             and 0 < before.st_size <= limit)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY)
    with os.fdopen(fd, "rb") as stream:
        _require(os.path.samestat(before, os.fstat(fd)))
        raw = stream.read(limit + 1)
        after = os.fstat(fd)
    _require(len(raw) == before.st_size and raw.isascii()
             and before.st_ctime_ns == after.st_ctime_ns and os.path.samestat(after, path.lstat()))
    return raw


def _receipt(result, manifest):
    _require(type(result) is dict and result.keys() == {"id", "view", "value", "task"}
             and type(result["id"]) is str and result["id"] == manifest["id"]
             and type(result["view"]) is str and result["view"] == manifest["view"]
             and type(result["task"]) is str and result["task"] == "app.1"
             and type(result["value"]) is int and 0 <= result["value"] <= 65536
             and (result["view"] != "total_mib" or result["value"] > 0))
    return json.dumps(result, sort_keys=True)


def main():
    stage = "identity"
    try:
        _require(sys.platform == "linux" and (os.geteuid(), os.getegid()) == _IDENTITY)
        stage = "registry"
        info = _STATE.lstat()
        _require(info.st_mode == stat.S_IFDIR | 0o700 and info.st_uid == os.geteuid())
        stage = "manifest"
        raw = _read("app", app_manifest.MAX_BYTES)
        stage = "pin"
        pin = _read("pin", 64).decode("ascii")
        stage = "verify"
        manifest = app_manifest.parse(raw, pin)
        stage = "registry"
        root = _STATE / "registry"
        root.mkdir(mode=0o700)
        stage = "install"
        app_registry.install(root, raw, pin)
        try:
            stage = "load"
            with app_registry.leased(root, pin) as (installed, fd):
                _require(type(installed) is bytes and installed == raw)
                stage = "runtime"
                result = app_runtime.run(installed, pin, lease_fd=fd)
            stage = "receipt"
            payload = _receipt(result, manifest)
        finally:
            # Remove only our verified install. Never publish before cleanup succeeds.
            # 仅卸载本次通过校验的应用，清理成功后才发布回执。
            previous, stage = stage, "uninstall"
            app_registry.uninstall(root, pin)
            stage = previous
    except (Exception, KeyboardInterrupt):
        print("PAOS_CORE_ERROR", stage, flush=True)
        return 1
    print("PAOS_CORE", payload, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
