"""Private Linux lab files, operated by a trusted host. / 可信宿主操作的 Linux 私有实验文件。"""
from contextlib import ExitStack, contextmanager
import ctypes
import json
import os
from pathlib import Path
import re
import stat
import sys


MAX_FILE_BYTES = 64 * 1024
MAX_BYTES = 1024 * 1024
MAX_ENTRIES = 128
MAX_DEPTH = 8
_MARKER = ".paos-userfs"
_STAGE = ".paos-next"
_RESERVED = (".git", "manifest.json", "checkpoint.json", "volumes", _MARKER, _STAGE,
             "pending", "next", "lock", "replacement", "cutover.json", "demo-final.json",
             "desktop.img", "edge.img", "vault.json", "identity.json", "peer.key")
_COMPONENT = re.compile("[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")


class UserFSError(RuntimeError):
    """Operation denied or publication uncertain. / 操作被拒或发布结果未决。"""


def _require(ok):
    if not ok:
        raise UserFSError("user files denied")


@contextmanager
def _guard():
    try:
        yield
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError):
        raise UserFSError("user files unavailable") from None


def validate_path(path):
    """Only relative document names. / 仅允许相对文档路径。"""
    _require(type(path) is str and 0 < len(path) < 65 * MAX_DEPTH)
    parts = path.split("/")
    _require(len(parts) <= MAX_DEPTH and all(_COMPONENT.fullmatch(p) for p in parts))


def _mount(fd):
    # Also reject bind mounts of directories on the same filesystem.
    # 同一文件系统上的绑定挂载也拒绝。
    with open(f"/proc/self/fdinfo/{fd}", "rb") as stream:
        for line in stream:
            if line.startswith(b"mnt_id:"):
                return int(line.split()[1])
    raise UserFSError("mount unavailable")


def _open(stack, parent, name, flags):
    fd = os.open(name, flags | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY, dir_fd=parent)
    stack.callback(os.close, fd)
    return fd


def _private(info, directory):
    _require(info.st_uid == os.geteuid())
    if directory:
        _require(info.st_mode == stat.S_IFDIR | 0o700)
    else:
        _require(info.st_mode == stat.S_IFREG | 0o600 and info.st_nlink == 1
                 and 0 <= info.st_size <= MAX_FILE_BYTES)


def _read(parent, name, info):
    _private(info, False)
    with ExitStack() as stack:
        fd = _open(stack, parent, name, os.O_RDONLY)
        _require(_mount(fd) == _mount(parent) and os.fstat(fd) == info)
        raw = os.pread(fd, MAX_FILE_BYTES + 1, 0)
        after = os.fstat(fd)
        _require(len(raw) == info.st_size == after.st_size and after.st_ctime_ns == info.st_ctime_ns)
        return raw


def _new(parent, name, raw):
    fd = os.open(name, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent)
    try:
        try:
            _require(os.write(fd, raw) == len(raw))
            os.fsync(fd)
            info = os.fstat(fd)
            _private(info, False)
            _require(info.st_size == len(raw) and os.pread(fd, MAX_FILE_BYTES + 1, 0) == raw)
            _require(os.path.samestat(info, os.stat(name, dir_fd=parent, follow_symlinks=False)))
        finally:
            os.close(fd)
    except (OSError, UserFSError):
        os.unlink(name, dir_fd=parent)
        os.fsync(parent)
        raise


def _mkdir(parent, name):
    os.mkdir(name, 0o700, dir_fd=parent)
    try:
        _private(os.stat(name, dir_fd=parent, follow_symlinks=False), True)
    except (OSError, UserFSError):
        # Undo only this new empty directory if umask removed owner access.
        # 若权限掩码移除了属主权限，仅撤回本次新建的空目录。
        os.rmdir(name, dir_fd=parent)
        os.fsync(parent)
        raise


def _root(stack, path, create):
    import fcntl

    # Traverse each ancestor by descriptor, including the private parent.
    # 逐层通过描述符定位，直至私有父目录。
    _require(path.name not in _RESERVED and not path.name.startswith(("retired-", "launch-", "consumed-")))
    directory = os.O_DIRECTORY | os.O_RDONLY
    parent = _open(stack, None, "/", directory)
    for part in path.parts[1:-1]:
        parent = _open(stack, parent, part, directory)
        info = os.fstat(parent)
        _require(info.st_uid in (0, os.geteuid())
                 and (not info.st_mode & 0o022 or info.st_mode & stat.S_ISVTX))
        for marker in (".git", "manifest.json", "checkpoint.json", "volumes", _MARKER):
            try:
                os.stat(marker, dir_fd=parent, follow_symlinks=False)
            except FileNotFoundError:
                continue
            raise UserFSError("reserved tree")
    _private(os.fstat(parent), True)
    if create:
        _mkdir(parent, path.name)
    root = _open(stack, parent, path.name, directory)
    fcntl.flock(root, fcntl.LOCK_EX | fcntl.LOCK_NB)
    info = os.fstat(root)
    _private(info, True)
    _require(_mount(root) == _mount(parent))
    marker = f"paos-userfs-v1 {info.st_dev} {info.st_ino}\n".encode("ascii")
    if create:
        _new(root, _MARKER, marker)
        os.fsync(root)
        os.fsync(parent)
    _require(_read(root, _MARKER, os.stat(_MARKER, dir_fd=root, follow_symlinks=False)) == marker)
    return root


class _Tree:
    """One locked snapshot of names and metadata. / 一次持锁的名称和元数据快照。"""

    def __init__(self, stack, root):
        self.dirs = {"": root}
        self.entries = {}
        self.total = 0
        self._scan(stack, "", root)

    def _scan(self, stack, prefix, parent):
        with os.scandir(parent) as children:
            for item in children:
                if not prefix and item.name == _MARKER:
                    continue
                path = prefix + item.name
                validate_path(path)
                _require(len(self.entries) < MAX_ENTRIES)
                info = item.stat(follow_symlinks=False)
                directory = stat.S_ISDIR(info.st_mode)
                _private(info, directory)
                self.entries[path] = info
                with ExitStack() as temp:
                    fd = _open(stack if directory else temp, parent, item.name,
                               os.O_DIRECTORY if directory else os.O_PATH)
                    _require(os.fstat(fd) == info and _mount(fd) == _mount(parent))
                if directory:
                    self.dirs[path] = fd
                    self._scan(stack, path + "/", fd)
                else:
                    self.total += info.st_size
                    _require(self.total <= MAX_BYTES)

    def target(self, path):
        validate_path(path)
        parent, _, name = path.rpartition("/")
        return self.dirs[parent], name

    def read(self, path):
        parent, name = self.target(path)
        return _read(parent, name, self.entries[path])

    def write(self, path, data, *, replace):
        parent, name = self.target(path)
        old = self.entries.get(path)
        _require(type(data) is bytes and len(data) <= MAX_FILE_BYTES)
        if old is None:
            _require(len(self.entries) < MAX_ENTRIES)
        else:
            _require(replace and path not in self.dirs)
        _require(self.total - (old.st_size if old else 0) + len(data) <= MAX_BYTES)
        _new(parent, _STAGE, data)
        # A leftover stage blocks all further access, including after a crash.
        # 中断遗留的暂存文件阻断后续访问。
        if old is None:
            _move(parent, _STAGE, parent, name)
        else:
            os.replace(_STAGE, name, src_dir_fd=parent, dst_dir_fd=parent)
        os.fsync(parent)


def _move(source, old, dest, new):
    # Linux RENAME_NOREPLACE, including empty directories. / 不覆盖已有目标，包括空目录。
    rename = ctypes.CDLL(None).renameat2
    _require(rename(source, os.fsencode(old), dest, os.fsencode(new), 1) == 0)


class UserFS:
    def __init__(self, root):
        with _guard():
            raw = os.fspath(root)
            _require(sys.platform == "linux" and os.geteuid() != 0 and type(raw) is str
                     and 0 < len(raw) <= 4096 and raw.isprintable() and "\\" not in raw)
            self.root = Path(raw)
            parts = self.root.parts
            _require(len(parts) >= 3 and len(parts) <= 64 and parts[0] == "/"
                     and str(self.root) == raw and ".." not in parts
                     and parts[1] not in ("proc", "sys", "run")
                     and (parts[1] != "dev" or parts[2] == "shm"))

    @classmethod
    def create(cls, root):
        fs = cls(root)
        with _guard(), ExitStack() as stack:
            _root(stack, fs.root, True)
        return fs

    @contextmanager
    def _locked(self):
        with _guard(), ExitStack() as stack:
            yield _Tree(stack, _root(stack, self.root, False))

    def list(self, path=""):
        with self._locked() as tree:
            if path != "":
                validate_path(path)
            _require(path in tree.dirs)
            return sorted(p.rpartition("/")[2] + ("/" if p in tree.dirs else "")
                          for p in tree.entries if p.rpartition("/")[0] == path)

    def mkdir(self, path):
        with self._locked() as tree:
            parent, name = tree.target(path)
            _require(len(tree.entries) < MAX_ENTRIES and path not in tree.entries)
            _mkdir(parent, name)
            os.fsync(parent)

    def read(self, path):
        with self._locked() as tree:
            return tree.read(path)

    def write(self, path, data):
        with self._locked() as tree:
            tree.write(path, data, replace=True)

    def copy(self, source, dest):
        with self._locked() as tree:
            tree.write(dest, tree.read(source), replace=False)

    def rename(self, old, new):
        with self._locked() as tree:
            source, name = tree.target(old)
            dest, target = tree.target(new)
            _require(old in tree.entries and new not in tree.entries and not new.startswith(old + "/"))
            if old in tree.dirs:
                for path in tree.entries:
                    if path.startswith(old + "/"):
                        validate_path(new + path[len(old):])
            _move(source, name, dest, target)
            os.fsync(dest)
            if source != dest:
                os.fsync(source)

    def remove(self, path):
        with self._locked() as tree:
            parent, name = tree.target(path)
            _require(path in tree.entries)
            if path in tree.dirs:
                os.rmdir(name, dir_fd=parent)
            else:
                os.unlink(name, dir_fd=parent)
            os.fsync(parent)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    try:
        _require(2 <= len(args) <= 4)
        root, command, *paths = args
        if command == "init" and not paths:
            UserFS.create(root)
            return 0
        fs = UserFS(root)
        if command == "list" and len(paths) <= 1:
            print(json.dumps(fs.list(*paths)))
        elif command == "read" and len(paths) == 1:
            sys.stdout.buffer.write(fs.read(*paths))
        elif command == "write" and len(paths) == 1:
            validate_path(paths[0])
            data = sys.stdin.buffer.read(MAX_FILE_BYTES + 1)
            _require(data)
            fs.write(paths[0], data)
        elif command == "mkdir" and len(paths) == 1:
            fs.mkdir(*paths)
        elif command in ("copy", "rename") and len(paths) == 2:
            getattr(fs, command)(*paths)
        elif command == "remove" and len(paths) == 1:
            fs.remove(*paths)
        else:
            raise UserFSError("invalid command")
    except (UserFSError, OSError):
        print("User file operation failed / 文件操作失败", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
