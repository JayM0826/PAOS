"""Offline, one-way copy of one trusted legacy image. Never activate old grants.
离线单向复制一个可信旧镜像，旧授权始终不生效。
"""
from contextlib import contextmanager
from copy import deepcopy
import json
import os
from pathlib import Path
import stat

from . import agent_service, agent_store


def _require(ok):
    if not ok:
        raise ValueError("legacy import rejected")


def _mapping(snapshot):
    # Reserve existing names before allocating aliases. Root wins ties.
    # 先保留全部原名，再分配别名。同名时根目录优先。
    reserved = set(snapshot["root"]) | set(snapshot["work"])
    aliases = (f"import{i}" for i in range(1, 33) if f"import{i}" not in reserved)
    used = set()
    mapping = {"root": {}, "work": {}}
    for folder, names in mapping.items():
        for name, text in sorted(snapshot[folder].items()):
            target = None
            if agent_service.valid_text(text):
                target = name if agent_service.valid_name(name) and name not in used else next(aliases)
                used.add(target)
            names[name] = target
    return mapping


def _archive(snapshot, source):
    _require(type(snapshot) is dict)
    if source == "home-v1":
        from . import task_store
        task_store.encode(snapshot)
        mapping = _mapping(snapshot)
    else:
        _require(source == "agent.2")
        agent_service.validate(snapshot)
        mapping = {}
    return dict(source=source, snapshot=snapshot, mapping=mapping)


def validate_legacy(legacy):
    if legacy is None:
        return
    _require(type(legacy) is dict and legacy.keys() == {"source", "snapshot", "mapping"})
    _require(legacy == _archive(legacy["snapshot"], legacy["source"]))


def summary(legacy):
    """Only format and counts may leave the archive. / 仅返回格式及数量。"""
    validate_legacy(legacy)
    if legacy is None:
        return dict(source=None, files=0, projected=0, archived=0, tasks=0)
    snapshot = legacy["snapshot"]
    if legacy["source"] == "home-v1":
        names = [name for group in legacy["mapping"].values() for name in group.values()]
        files, archived = len(names), names.count(None)
    else:
        files, archived = len(snapshot["files"]), 0
    return dict(source=legacy["source"], files=files, projected=files - archived,
                archived=archived, tasks=len(snapshot["tasks"]))


def import_state(legacy):
    from . import domain_service

    _require(legacy is not None)
    validate_legacy(legacy)
    state = domain_service.new_state()
    state["legacy"] = deepcopy(legacy)
    snapshot = legacy["snapshot"]
    if legacy["source"] == "home-v1":
        for folder, mapping in legacy["mapping"].items():
            for name, target in mapping.items():
                if target is not None:
                    state["base"]["files"][target] = dict(text=snapshot[folder][name], version=1)
    else:
        state["base"] = base = deepcopy(snapshot)
        for task in base["tasks"]:
            if task["status"] in ("draft", "approved"):
                task["status"] = "revoked"
        state["bindings"] = [None] * len(base["tasks"])
    domain_service.validate(state)
    return state


@contextmanager
def _source(path):
    import fcntl

    # Pin a regular file before opening it. No device, symlink or write lock.
    # 先固定普通文件，不接受设备或符号链接，不对源卷加写锁。
    handle = os.open(path, os.O_PATH | os.O_NOFOLLOW)
    try:
        info = os.fstat(handle)
        _require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size == agent_store.SIZE)
        fd = os.open(f"/proc/self/fd/{handle}", os.O_RDONLY)
    finally:
        os.close(handle)
    with os.fdopen(fd, "rb"):
        fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        header = os.pread(fd, len(agent_store._HEADER), 0)
        if header == agent_store._HEADER:
            generation, _, _, snapshot = agent_store._read(fd)
            _require(generation > 0)
            legacy = _archive(snapshot, "agent.2")
        else:
            from . import journal, task_store
            # journal.read takes an exclusive lock. Keep the shared lease instead.
            # journal.read 会取得排他锁，此处保持只读共享锁。
            (generation, data), _ = journal._current(fd)
            legacy = _archive(task_store.decode(data, generation), "home-v1")
        yield info, legacy


def _create(target):
    with open(target, "xb", buffering=0,
              opener=lambda p, flags: os.open(p, flags | os.O_NOFOLLOW, 0o600)) as image:
        _require(image.write(agent_store.blank()) == agent_store.SIZE)
        os.fsync(image.fileno())
    directory = os.open(target.parent, os.O_DIRECTORY | os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def migrate(source, destination, *, fresh=False, image_sha256=None, hook=lambda stage: None):
    """Publish once, only to a separate, private, pre-seeded blank image.
    仅向单独预置的私有空卷发布一次。
    """
    from . import domain_service

    _require(type(fresh) is bool and callable(hook))
    _require(image_sha256 is None or fresh and type(image_sha256) is str and len(image_sha256) == 64
             and all(c in "0123456789abcdef" for c in image_sha256))
    with _source(source) as (old, legacy):
        state = import_state(legacy)
        target = Path(destination)
        if fresh:
            _create(target)
        info = target.lstat()
        _require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
                 and info.st_mode & 0o077 == 0 and not os.path.samestat(old, info))
        with agent_store.Store(target, hook) as store:
            _require(os.path.samestat(info, os.fstat(store._fd)) and store.load() == {})
            current = os.lstat(source)
            _require(os.path.samestat(old, current) and old.st_ctime_ns == current.st_ctime_ns)
            store.save(state)
            saved = store.load()
            _require(saved == state)
            domain_service.validate(saved)
            report = summary(saved["legacy"])
            if image_sha256 is not None:
                # Bind only the verified publication, under the same exclusive lease.
                # 在同一独占锁内，只为已发布且回读验证通过的目标卷绑定启动镜像。
                fd = store._fd
                os.setxattr(fd, "user.paos-agent", image_sha256.encode("ascii"), os.XATTR_CREATE)
                try:
                    os.fsync(fd)
                except OSError:
                    os.removexattr(fd, "user.paos-agent")
                    os.fsync(fd)
                    raise
        return report


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--fresh", action="store_true", help="Create a new image / 新建目标卷")
    parser.add_argument("--image-sha256", help="Trusted target boot image digest / 可信目标启动镜像摘要")
    args = parser.parse_args(argv)
    print(json.dumps(migrate(args.source, args.destination, fresh=args.fresh,
                             image_sha256=args.image_sha256), sort_keys=True))


if __name__ == "__main__":
    main()
