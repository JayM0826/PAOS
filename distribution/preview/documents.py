"""Trusted local owner edits only. Serialize with Broker operations.
仅限可信本机所有者编辑，调用方须与资源代理操作串行化。
"""
import os
from pathlib import Path

from .broker import (_FILES, _TEXT, _check, _directory, _entries, _publish,
                     _scope, _version)


def put(root: Path, scope: str, name: str, raw: bytes) -> None:
    """Create or replace one UTF-8 document in a broker-initialized volume.
    在代理初始化过的卷内新建或替换 UTF-8 文档。
    """
    _scope("documents.read", scope)
    _check(type(name) is str and name not in ("", ".", "..") and name.isprintable()
           and len(name.encode()) <= 255 and "/" not in name and "\\" not in name)
    _check(type(raw) is bytes and len(raw) <= _TEXT and "\0" not in raw.decode())
    with _directory(root) as volume, _directory("docs", volume) as docs:
        device = os.fstat(volume).st_dev
        _check(os.fstat(docs).st_dev == device)
        try:
            os.mkdir(scope, mode=0o700, dir_fd=docs)
        except FileExistsError:
            pass
        else:
            os.fsync(docs)
        with _directory(scope, docs) as folder:
            _check(os.fstat(folder).st_dev == device)
            before = _version(os.fstat(folder))
            sizes = {key: len(body) for key, body in _entries(folder)}
            sizes[name] = len(raw)
            _check(len(sizes) <= _FILES and sum(sizes.values()) <= _TEXT)

            def recheck():
                _check(_version(os.fstat(folder)) == before)

            _publish(docs, folder, name, raw, recheck)
