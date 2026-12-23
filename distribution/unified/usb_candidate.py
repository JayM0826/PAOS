"""Full PC candidate file only. No drive or activation interface.
仅导出 Full PC 候选普通文件，无磁盘设备或激活接口。
"""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

from . import pc_preflight as pc


IMAGE = pc.build.IMAGE
PART = ".incomplete"
SCHEMA = "paos.unified.usb_candidate.v1"
FLAGS = dict(pc.FLAGS, device_write_allowed=False)


def _private(folder):
    info = folder.lstat()
    pc._require(info.st_mode == stat.S_IFDIR | 0o700 and info.st_uid == os.geteuid())
    return info


@contextmanager
def _directory(path):
    before = _private(path)
    fd = os.open(path, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY)
    try:
        pc._require(os.path.samestat(before, os.fstat(fd)))
        yield fd
        pc._require(os.path.samestat(before, _private(path)))
    finally:
        os.close(fd)


def _copy(source, directory, expected):
    h = hashlib.sha256()
    with pc._open(source, pc.IMAGE_BYTES) as stream:
        pc._require(os.fstat(stream.fileno()).st_size == pc.IMAGE_BYTES)
        fd = os.open(PART, os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_WRONLY,
                     0o600, dir_fd=directory)
        with os.fdopen(fd, "wb") as output:
            remaining = pc.IMAGE_BYTES
            while remaining:
                size = min(1 << 20, remaining)
                data = stream.read(size)
                pc._require(len(data) == size and output.write(data) == size)
                h.update(data)
                remaining -= size
            pc._require(not stream.read(1) and h.hexdigest() == expected)
            output.flush()
            os.fsync(fd)


def _readback(directory, name, expected):
    pc._require(os.listdir(directory) == [name])
    before = os.stat(name, dir_fd=directory, follow_symlinks=False)
    pc._require(before.st_mode == stat.S_IFREG | 0o600 and before.st_uid == os.geteuid()
                and before.st_size == pc.IMAGE_BYTES and before.st_nlink == 1)
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    with os.fdopen(fd, "rb") as stream:
        pc._require(pc._stamp(before) == pc._stamp(os.fstat(fd)))
        pc.disk.verify_gpt(stream)
        pc._require(pc.disk.digest(stream).hex() == expected)
        after = os.stat(name, dir_fd=directory, follow_symlinks=False)
        pc._require(pc._stamp(before) == pc._stamp(os.fstat(fd)) == pc._stamp(after))
    return before


def candidate(action, bundle, pin, out):
    """Require exclusive control of local inputs and scratch storage.
    要求独占本地输入与临时存储。
    """
    pc._require(action in ("export", "verify"))
    source = pc._root(bundle)
    dest = Path(out)
    pc._require(str(dest) == os.fspath(out) and dest.name not in ("", ".", "..")
                and all(c.isprintable() and c not in "\\:" for c in dest.name)
                and not dest.is_relative_to(source) and not source.is_relative_to(dest)
                and not dest.is_relative_to(pc.build.ROOT))
    parent = pc._root(dest.parent)
    _private(parent)
    pc._require(not any(os.path.lexists(folder / marker) for folder in dest.parents
                        for marker in (".git", "manifest.json", "checkpoint.json", "volumes",
                                       "desktop.img", "edge.img", IMAGE)))
    report = pc.preflight(source, pin, "full")
    image, = report["images"]
    expected = image["sha256"]
    pc._require(report["result"] == "verified" and report["manifest_sha256"] == pin
                and pc._digest(expected) and image == pc._image("full", expected)
                and report["activation_allowed"] is False
                and report["physical_evidence"] == report["boot_test"] == "not_run")
    with _directory(parent) as base:
        if action == "export":
            os.mkdir(dest.name, mode=0o700, dir_fd=base)
            os.fsync(base)
        with _directory(dest) as directory:
            if action == "export":
                _copy(source / "full" / IMAGE, directory, expected)
                before = _readback(directory, PART, expected)
                # Publish without replacing an existing name. / 发布时禁止覆盖已有项。
                os.link(PART, IMAGE, src_dir_fd=directory, dst_dir_fd=directory, follow_symlinks=False)
                os.unlink(PART, dir_fd=directory)
                os.fsync(directory)
                published = os.stat(IMAGE, dir_fd=directory, follow_symlinks=False)
                pc._require(os.path.samestat(before, published) and published.st_nlink == 1
                            and published.st_mtime_ns == before.st_mtime_ns
                            and published.st_mode == before.st_mode and published.st_size == before.st_size)
            else:
                _readback(directory, IMAGE, expected)
            pc._require(os.listdir(directory) == [IMAGE])
    return dict(schema=SCHEMA, action=action, result="verified", manifest_sha256=pin,
                image=image, readback="sha256", **FLAGS)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    try:
        pc._require(len(args) == 4)
        result = candidate(*args)
    except (ValueError, OSError, RuntimeError, KeyError, TypeError):
        print(json.dumps(dict(schema=SCHEMA, result="denied", **FLAGS), sort_keys=True))
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
