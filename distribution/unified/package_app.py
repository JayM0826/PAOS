"""Run a bounded declarative text app. / 执行受限的声明式文本应用。"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import sys

from . import userfs


MAX_PACKAGE = 2048
_METRICS = ("characters", "words", "lines", "digits")


class PackageError(RuntimeError):
    """Invalid package, authority or input. / 应用包、授权或输入不合法。"""


def _require(ok):
    if not ok:
        raise PackageError("package operation denied")


def _unique(pairs):
    data = dict(pairs)
    _require(len(data) == len(pairs))
    return data


def preview(raw):
    """Inspect bytes without touching user files. / 预览时不访问用户文件。"""
    _require(type(raw) is bytes and 0 < len(raw) <= MAX_PACKAGE)
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        raise PackageError("invalid package") from None
    _require(type(data) is dict and data.keys() == {"version", "id", "capability", "metrics"})
    _require(type(data["version"]) is int and data["version"] == 1)
    _require(type(data["id"]) is str and re.fullmatch("[a-z][a-z0-9-]{0,31}", data["id"]))
    _require(data["capability"] == "read-selected-text-v1")
    metrics = data["metrics"]
    _require(type(metrics) is list and 1 <= len(metrics) <= len(_METRICS)
             and all(item in _METRICS for item in metrics) and len(set(metrics)) == len(metrics))
    return dict(data, sha256=sha256(raw).hexdigest())


def _measure(raw, metrics):
    _require(type(raw) is bytes and len(raw) <= userfs.MAX_FILE_BYTES)
    try:
        text = raw.decode("utf-8")
    except UnicodeError:
        raise PackageError("invalid text") from None
    result = {}
    for metric in metrics:
        if metric == "characters":
            result[metric] = len(text)
        elif metric == "words":
            result[metric] = len(text.split())
        elif metric == "lines":
            result[metric] = len(text.splitlines())
        elif metric == "digits":
            result[metric] = sum(ch.isdecimal() for ch in text)
        else:
            raise PackageError("unknown metric")
    return result


class Session:
    """Trusted single-owner host, one installation and one live grant at a time.
    可信单一宿主，每次仅一个安装实例和一个有效授权。
    """
    def __init__(self, fs):
        self._fs = fs
        self.uninstall()

    def install(self, raw, expected):
        _require(self._digest is None)
        proposal = preview(raw)
        _require(type(expected) is str and expected == proposal["sha256"])
        self._metrics = tuple(proposal["metrics"])
        self._digest = expected

    def grant(self, digest, path):
        self.revoke()
        _require(type(digest) is str and digest == self._digest)
        userfs.validate_path(path)
        self._path = path
        self._ticket = object()
        return self._ticket

    def run(self, ticket):
        _require(ticket is not None and ticket is self._ticket)
        path = self._path
        self.revoke()  # Consume before I/O, including failures. / 读取前消耗，失败也不重试。
        return _measure(self._fs.read(path), self._metrics)

    def revoke(self):
        self._ticket = self._path = None

    def uninstall(self):
        self.revoke()
        self._digest = self._metrics = None


def _read_package(path):
    info = path.lstat()
    _require(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= MAX_PACKAGE)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY)
    with os.fdopen(fd, "rb") as stream:
        _require(os.fstat(fd) == info)
        raw = stream.read(MAX_PACKAGE + 1)
        _require(len(raw) == info.st_size)
        return raw


class _Once(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest) is not None:
            parser.error("duplicate option")
        setattr(namespace, self.dest, values)


def main(argv=None):
    parser = argparse.ArgumentParser(allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("preview", allow_abbrev=False)
    inspect.add_argument("package", type=Path)
    run = commands.add_parser("run", allow_abbrev=False)
    run.add_argument("package", type=Path)
    run.add_argument("--root", action=_Once, required=True)
    run.add_argument("--path", action=_Once, required=True)
    run.add_argument("--approve", action=_Once, required=True, metavar="SHA256")
    args = parser.parse_args(argv)
    try:
        _require(sys.platform == "linux" and os.geteuid() != 0)
        raw = _read_package(args.package)
        result = preview(raw)
        if args.command == "run":
            _require(args.approve == result["sha256"])
            userfs.validate_path(args.path)
            session = Session(userfs.UserFS(args.root))
            try:
                session.install(raw, args.approve)
                result["counts"] = session.run(session.grant(args.approve, args.path))
            finally:
                session.uninstall()
            result["installed"] = False
        print(json.dumps(result, sort_keys=True))
        return 0
    except (PackageError, userfs.UserFSError, OSError, ValueError):
        print("DENIED / 已拒绝", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
