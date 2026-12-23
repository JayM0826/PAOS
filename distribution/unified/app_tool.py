"""Trusted Linux operator CLI for one pinned app. / 单应用摘要核验与管理命令行。"""
import json
import os
from pathlib import Path
import stat
import sys

from . import app_manifest, app_registry


_USAGE = """Linux operator / Linux 操作员
  install ROOT MANIFEST --pin SHA256
  run ROOT --pin SHA256 --cli /absolute/path/to/paos
  remove ROOT --pin SHA256
Use a private 0700 directory, independently approved pin and trusted Core executable.
请使用私有 0700 目录、独立获批的摘要和可信核心程序。"""


def _require(ok):
    if not ok:
        raise ValueError("application operation refused")


def _regular(path):
    _require(path.resolve(strict=True) == path)
    info = path.lstat()
    _require(stat.S_ISREG(info.st_mode))
    return info


def _manifest(source):
    path = Path(source).absolute()
    info = _regular(path)
    _require(0 < info.st_size <= app_manifest.MAX_BYTES)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY)
    try:
        _require(os.fstat(fd) == info)
        raw = os.pread(fd, app_manifest.MAX_BYTES + 1, 0)
        _require(len(raw) == info.st_size and os.fstat(fd).st_ctime_ns == info.st_ctime_ns)
        return raw
    finally:
        os.close(fd)


def _run(root, pin, cli):
    # Only the operator selects the trusted Core binary. No manifest paths.
    # 可信核心程序仅由操作员选择，清单不能提供程序路径。
    path = Path(cli)
    _require(path.is_absolute() and str(path) == cli)
    info = _regular(path)
    _require(not info.st_mode & (stat.S_ISUID | stat.S_ISGID) and os.access(path, os.X_OK))
    from . import app_runtime

    with app_registry.leased(root, pin) as (raw, fd):
        manifest = app_manifest.parse(raw, pin)
        result = app_runtime.run(raw, pin, cli=cli, lease_fd=fd)
    _require(type(result) is dict and result.keys() == {"id", "view", "value", "task"}
             and result["id"] == manifest["id"] and result["view"] == manifest["view"]
             and result["task"] == "app.1" and type(result["value"]) is int
             and int(manifest["view"] == "total_mib") <= result["value"] < 10**10)
    return dict(status="done", view=manifest["view"], value=result["value"])


def _execute(args):
    _require(sys.platform == "linux" and os.geteuid() != 0 and 4 <= len(args) <= 6)
    command, folder, *options = args
    root = Path(folder).absolute()
    _require(bool(folder) and root.resolve(strict=True) == root)
    info = root.lstat()
    _require(info.st_uid == os.geteuid() and info.st_mode == stat.S_IFDIR | 0o700)
    if command == "install":
        source, flag, pin = options
        _require(flag == "--pin" and source and not source.startswith("-"))
        app_registry.install(root, _manifest(source), pin)
        return dict(status="installed")
    if command == "remove":
        flag, pin = options
        _require(flag == "--pin")
        app_registry.uninstall(root, pin)
        return dict(status="removed")
    _require(command == "run" and len(options) == 4 and set(options[::2]) == {"--cli", "--pin"})
    flags = dict(zip(options[::2], options[1::2]))
    return _run(root, flags["--pin"], flags["--cli"])


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if args == ["--help"]:
        print(_USAGE)
        return 0
    try:
        result = _execute(args)
    except (ValueError, OSError, RuntimeError, TypeError, ImportError):
        # A failed acknowledgment can leave a write uncertain. Never retry.
        # 应答失败时写入可能已生效，不自动重试。
        print("Application operation failed / 应用操作失败", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
