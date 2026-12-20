"""Read-only cross-check of a committed resident lab pair. / 只读复核已提交的常驻双端状态。"""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

from . import core, identity, vault


_ROLES = ("desktop", "edge")
_VOLUME = 32 * 1024**2
_SCHEMA = "paos.resident.inspect.v1"
_ROOT = {".": "040755/0/0", "..": "040755/0/0", "lost+found": "040700/0/0",
         ".resident-role": "100600/0/0", "PAOS-RESIDENT-90": "100644/0/0",
         "session": "040700/1101/1101"}
_SESSION = {".": _ROOT["session"], "..": _ROOT["."],
            **dict.fromkeys(("identity.json", "core.lock", "core.db"), "100600/1101/1101")}


class InspectionError(RuntimeError):
    """No permission to boot, repair or retry. / 不提供启动、修复或重试权限。"""


def _require(ok):
    if not ok:
        raise InspectionError("resident inspection blocked")


def _image(src, dst, expected):
    # Only a private sealed copy can reach the filesystem tools. No loop device or mount.
    # 文件系统工具只读私有密封副本，不使用回环设备或挂载。
    import fcntl
    info = os.fstat(src)
    _require(info.st_mode == stat.S_IFREG | 0o600 and info.st_nlink == 1
             and info.st_size == _VOLUME and info.st_uid == os.geteuid()
             and fcntl.fcntl(src, fcntl.F_GETFL) & os.O_ACCMODE == os.O_RDONLY)
    for offset in range(0, _VOLUME, 1 << 20):
        data = os.pread(src, 1 << 20, offset)
        _require(len(data) == 1 << 20 and os.write(dst, data) == len(data))
    fcntl.fcntl(dst, fcntl.F_ADD_SEALS, fcntl.F_SEAL_WRITE | fcntl.F_SEAL_GROW
                | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_SEAL)
    # Compare the sealed copy with the digest from the previously checked manifest.
    # 密封后对实际交付的副本复算摘要，核对已校验的清单。
    _require(os.fstat(dst).st_size == _VOLUME)
    digest = sha256()
    for offset in range(0, _VOLUME, 1 << 20):
        data = os.pread(dst, 1 << 20, offset)
        _require(len(data) == 1 << 20)
        digest.update(data)
    _require(digest.hexdigest() == expected)
    # ext4 lab profile only. Reject an external journal and pending recovery before fsck.
    # 检查前排除外置日志和待回放状态，仅接受实验用 ext4 格式。
    sb = os.pread(dst, 1024, 1024)
    _require(sb[56:60] == b"\x53\xef\x01\x00" and sb[96] & 0x0c == 0
             and sb[120:136] == b"PAOSSTATE".ljust(16, b"\0")
             and sb[208:232] == bytes(16) + (8).to_bytes(4, "little") + bytes(4))


def _tool(fd, command=None, limit=8192):
    check = command is None
    args = ["/usr/sbin/e2fsck", "-fn"] if check else ["/usr/sbin/debugfs", "-R", command]
    with os.fdopen(os.memfd_create("resident-output"), "w+b") as out:
        subprocess.run(["/usr/bin/prlimit", "--as=268435456", "--cpu=10", f"--fsize={limit + 1}",
                        "--", *args, f"/proc/self/fd/{fd}"], pass_fds=(fd,), timeout=15, check=True,
                       cwd="/", stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL if check else out, env={"LC_ALL": "C"})
        out.seek(0)
        data = out.read(limit + 1)
        _require(len(data) <= limit)
        return data


def _listing(fd, folder, expected):
    sizes, inodes = {}, set()
    for line in _tool(fd, "ls -p " + folder).decode("ascii").split("\n"):
        if line in ("", "/0/000000/0/0//0/"):
            continue
        start, inode, mode, uid, gid, name, size, end = line.split("/")
        _require(not start and not end and inode.isdecimal() and int(inode) > 0
                 and name not in sizes and expected.get(name) == f"{mode}/{uid}/{gid}")
        if mode.startswith("04"):
            _require(not size)
            sizes[name] = None
        else:
            _require(inode not in inodes and size.isdecimal())
            inodes.add(inode)
            sizes[name] = int(size)
    _require(sizes.keys() == expected.keys())
    return sizes


def _files(fd, role):
    _tool(fd)
    root = _listing(fd, "/", _ROOT)
    _listing(fd, "/lost+found", {".": _ROOT["lost+found"], "..": _ROOT["."]})
    session = _listing(fd, "/session", _SESSION)
    for name, value in (("PAOS-RESIDENT-90", b"PAOS-ASSIST-60\n"),
                        (".resident-role", role.encode("ascii") + b"\n")):
        _require(root[name] == len(value) and _tool(fd, "cat /" + name) == value)
    _require(session["core.lock"] == 0 and 0 < session["identity.json"] <= 8192
             and 0 < session["core.db"] <= 8 << 20)
    record = _tool(fd, "cat /session/identity.json")
    db = _tool(fd, "cat /session/core.db", limit=8 << 20)
    _require(len(record) == session["identity.json"] and len(db) == session["core.db"])
    return record, db


def _identity(raw, role, info):
    fields = json.loads(raw)
    _require(type(fields) is dict)
    fields.pop("sha256", None)
    record = identity._Record(**fields)
    _require(record.encode() == raw and record.role == role and record.grant is True
             and record.domain == info.domain and record.enrollment == info.enrollments[role]
             and re.fullmatch("[0-9a-f]{64}", record.nonce)
             and identity.Identity(record).device == info.devices[role]
             and type(record.generation) is int and record.generation == 1
             and type(record.boots) is int and record.boots == info.generation
             and type(record.revision) is int and record.revision == record.boots + (role == "desktop"))


def _events(role, n):
    sequence = [("enroll", "operator"), ("enroll", role), ("enroll", "enrollment"),
                ("bind_identity", "enrollment"), ("register", "comparison"),
                ("start_service", "comparison"), ("account_created", "resident")]
    for number in range(1, n + 1):
        task, invoke = f"comparison.{number}", f"call.{number}"
        sequence.extend([("grant", f"grant.{number}"), ("task.submitted", task),
                         ("step.claimed", task), ("reserved", invoke), ("hold_started", invoke),
                         ("settled", invoke), ("step.finished", task), ("revoke_task", task),
                         ("task.completed", task)])
    return [dict(seq=index, kind=kind, subject=subject)
            for index, (kind, subject) in enumerate(sequence, 1)]


def _receipts(db, role, info, cli):
    # Use a dedicated read-only Rust reader, never Ledger.__enter__ or recovery.
    # 只启动 Rust 只读接口，不进入常驻账本启动或恢复流程。
    n = info.generation
    reader = core.Client(db, info.domain, read_only=True)
    reader.args[0] = str(cli)
    result = []
    with reader:
        call = reader.call
        _require(call("store_info") == dict(version=2, archived=False))
        _require(call("verify_identity", id="enrollment", epoch=1,
                      fingerprint=info.enrollments[role]) == {})
        _require(call("list_services") == {"services": [dict(id="comparison", device=role,
                 capability=core._CAPABILITY[role], state="RUNNING")]})
        events = _events(role, n)
        _require(call("status") == dict(accounts=1, events=len(events), principals=3, services=1, tasks=n))
        _require(call("balance", account="resident")["remaining"] == core.BUDGET - n)
        for offset in range(0, len(events), 64):
            _require(call("events", after=offset, limit=64) == {"events": events[offset:offset + 64]})
        for number in range(1, n + 1):
            task = f"comparison.{number}"
            row = call("inspect", id=task, receipts=True)
            winner = row["result"]
            _require(winner in ("desktop", "edge", "equal")
                     and row == dict(state="DONE", next=1, result=winner,
                                     steps=[dict(index=0, service="comparison", result=winner)]))
            binding = identity._digest(f"{info.enrollments[role]}:{role}:{task}".encode("ascii"))
            _require(call("hold", account="resident", invocation=f"call.{number}") ==
                     dict(task=task, index=0, binding=binding, ceiling=1, state="SETTLED", actual=1))
            result.append(winner)
    return result


def _role(role, info, cli):
    with os.fdopen(os.memfd_create("resident-snapshot", os.MFD_ALLOW_SEALING), "w+b") as disk:
        _image(info.volumes[role], disk.fileno(), info.images[role])
        raw, data = _files(disk.fileno(), role)
    _identity(raw, role, info)
    with tempfile.TemporaryDirectory(dir="/dev/shm") as tmp:
        db = Path(tmp).resolve(strict=True) / "core.db"
        with db.open("xb") as output:
            os.fchmod(output.fileno(), 0o600)
            output.write(data)
        result = _receipts(db, role, info, cli)
        _require(list(db.parent.iterdir()) == [db] and db.read_bytes() == data)
        return result


def inspect_pair(root: Path, cli: Path):
    """Only counts leave the private workspace. / 私有区外仅发布汇总数。"""
    try:
        _require(sys.platform == "linux" and os.geteuid() != 0 and cli.is_absolute()
                 and cli.resolve(strict=True) == cli and cli.is_file() and os.access(cli, os.X_OK))
        with vault.inspect(root) as info:
            n = info.generation
            _require(info.dirty is False and type(n) is int and 1 <= n <= 32
                     and set(info.devices) == set(info.enrollments) == set(info.volumes) == set(_ROLES)
                     and len(set(info.devices.values())) == len(set(info.enrollments.values())) == 2)
            _require(_role("desktop", info, cli) == _role("edge", info, cli))
        return dict(schema=_SCHEMA, status="consistent", generation=n, matched_receipts=n,
                    remaining_per_role=core.BUDGET - n, repair=False, physical="not_run")
    except (RuntimeError, OSError, ValueError, TypeError, KeyError, AttributeError,
            RecursionError, subprocess.SubprocessError, OverflowError):
        raise InspectionError("resident inspection blocked") from None


def main(args):
    try:
        _require(len(args) == 2)
        report = inspect_pair(Path(args[0]), Path(args[1]))
    except InspectionError:
        print(json.dumps(dict(schema=_SCHEMA, status="blocked", repair=False, physical="not_run")))
        return 1
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
