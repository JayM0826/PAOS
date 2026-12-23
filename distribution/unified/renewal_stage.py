"""Prepare a private replacement pair under the caller's host lock.
由调用方持有宿主锁，离线准备私有替换卷对。
"""
from contextlib import ExitStack
from hashlib import sha256
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from ..fabric import enroll
from ..resident import inspect_store as disk
from . import anchor, audit, provision as p


def _state(fd, role):
    logical = p.enrollment(fd, role)
    raw = disk._tool(fd, "cat /session/identity.json")
    record = audit._record(raw, role, *logical)
    p._require(role != "desktop" or not record.grant)
    core = disk._tool(fd, "cat /session/core.db", limit=8 << 20)
    reports = (disk._tool(fd, "cat /users/reports.json", limit=524288)
               if role == "desktop" else b"")
    notes = disk._tool(fd, "cat /users/notes.json", limit=1024) if role == "desktop" else b""
    files = disk._tool(fd, "cat /users/files.json", limit=4096) if role == "desktop" else b""
    return logical, raw, *(sha256(item).digest() for item in (core, reports, notes, files))


def _replace(source, role, folder, logical, target):
    data = {name: (folder / name).read_bytes() for name in p._FILES}
    for name, value in data.items():
        p._require(value != disk._tool(source, "cat /enroll/" + name))
    data["anchor.json"] = anchor.encode(role, *logical, *anchor.wire(role, data))
    p._write(folder / "anchor.json", data["anchor.json"])
    commands = []
    for name in data:
        path = "/enroll/" + name
        if name != "anchor.json" or disk._tool(source, "cat " + path):
            commands.append("rm " + path)
        commands.extend((f"write {name} {path}", f"set_inode_field {path} uid 0",
                         f"set_inode_field {path} gid 0", f"set_inode_field {path} mode 0100600"))

    # Fixed filenames only. The only writable target is a new anonymous copy.
    # 仅使用固定文件名，唯一可写目标为新建匿名副本。
    with os.fdopen(os.memfd_create("unified-renew"), "w+b") as image:
        fd = image.fileno()
        p._require(os.write(fd, os.pread(source, p.SIZE, 0)) == p.SIZE)
        subprocess.run(["/usr/bin/prlimit", "--as=268435456", "--cpu=10", f"--fsize={p.SIZE}",
                        "--", "/usr/sbin/debugfs", "-w", "-f", "-", f"/proc/self/fd/{fd}"],
                       input=("\n".join(commands) + "\n").encode("ascii"), cwd=folder,
                       pass_fds=(fd,), check=True, timeout=15, env={"LC_ALL": "C"},
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        raw = os.pread(fd, p.SIZE, 0)
        p._require(len(raw) == os.fstat(fd).st_size == p.SIZE)
        p._write(target, raw)
        return sha256(raw).hexdigest(), data


def stage(old: Path, pins: dict, new: Path) -> dict:
    """Return verified pins only. Publication and checkpoint audit belong to the caller.
    仅返回核验后的摘要，发布和检查点审计由调用方负责。
    """
    with p._guard(), ExitStack() as stack:
        window = p.LaunchWindow("endurance")
        files, previous = p._pair(stack, old, pins, False, False, window, renewal=True)
        p._parent(new)
        p._require(not new.is_relative_to(old))
        sources, states = {}, {}
        for role, fd in files.items():
            src = os.memfd_create("unified-source", os.MFD_ALLOW_SEALING)
            stack.callback(os.close, src)
            disk._image(fd, src, pins[role])
            sources[role] = src
            states[role] = _state(src, role)

        new.mkdir(mode=0o700)
        p._directory(new)
        updated, expected = {}, {}
        with TemporaryDirectory(dir="/dev/shm") as tmp:
            folder = Path(tmp).resolve()
            enroll.provision(folder, approve=True)
            for role in p.ROLES:
                updated[role], expected[role] = _replace(
                    sources[role], role, folder / role, states[role][0], new / (role + ".img"))
        validity = p.validate(new, updated, fresh=False, window=window)
        p._require(min(end for _, end in validity.values()) >
                   min(end for _, end in previous.values()))
        for role in p.ROLES:
            fd, _ = audit._snapshot(stack, new / (role + ".img"), updated[role])
            p._require(_state(fd, role) == states[role])
            for name, value in expected[role].items():
                p._require(disk._tool(fd, "cat /enroll/" + name) == value)
        for directory in (new, new.parent):
            fd = os.open(directory, os.O_DIRECTORY | os.O_NOFOLLOW)
            stack.callback(os.close, fd)
            os.fsync(fd)
        p._require(window._sample() < min(end for _, end in previous.values()))
        return updated
