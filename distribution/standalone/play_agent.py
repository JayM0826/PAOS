"""Offline Agent serial client. Type help, then quit. / 离线串口客户端，输入 help 查看帮助，quit 关机。"""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import select
import stat
import subprocess
import sys
import time

from distribution.constellation.machines import require
from distribution.unified import agent_cli, agent_service, agent_store, recovery_guest
from . import agent_vm, core_vm, shared_vm


_PIN = "user.paos-agent"
_QUIT = dict(ok=True, data=dict(quit=True))


def _check(fd):
    generation, _, _, state = agent_store._read(fd)
    if generation:
        if state.get("schema") == "domain.1":
            from distribution.unified import domain_service
            domain_service.validate(state)
        else:
            agent_service.validate(state)


def _disk(stack, session, sha, fresh):
    import fcntl

    if fresh:
        session.mkdir(mode=0o700)
    core_vm._private(session)
    directory = os.open(session, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY)
    stack.callback(os.close, directory)
    if fresh:
        fd = os.open("agent.img", os.O_CREAT | os.O_EXCL | os.O_RDWR | os.O_NOFOLLOW,
                     0o600, dir_fd=directory)
    else:
        # Inspect before opening for I/O. / 先检查类型，不打开设备进行读写。
        handle = os.open("agent.img", os.O_PATH | os.O_NOFOLLOW, dir_fd=directory)
        stack.callback(os.close, handle)
        info = os.fstat(handle)
        require(info.st_mode == stat.S_IFREG | 0o600 and info.st_uid == os.geteuid()
                and info.st_nlink == 1 and info.st_size == agent_store.SIZE, "private agent file required")
        fd = os.open(f"/proc/self/fd/{handle}", os.O_RDWR)
    stack.callback(os.close, fd)
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    require(os.listdir(directory) == ["agent.img"], "dedicated session required")
    if fresh:
        os.setxattr(fd, _PIN, sha.encode("ascii"), os.XATTR_CREATE)
        require(os.pwrite(fd, agent_store.blank(), 0) == agent_store.SIZE, "short volume write")
        os.fsync(fd)
        os.fsync(directory)
    require(os.getxattr(fd, _PIN) == sha.encode("ascii"), "agent image changed")
    _check(fd)
    return fd


def _commands(source, process):
    # Avoid buffered readline + select losing already-prefetched commands.
    # 逐字节限长读取，避免 select 漏掉已预读的管道指令。
    data = bytearray()
    while True:
        require(process.poll() is None, "emulator stopped")
        ready, _, _ = select.select([source, process.stdout], [], [], .25)
        require(process.stdout not in ready, "unexpected serial output")
        if source not in ready:
            continue
        char = os.read(source, 1)
        if char and char != b"\n":
            if len(data) <= agent_cli._LIMIT + 1:
                data.extend(char)
            continue
        if char or data:
            line = data.removesuffix(b"\r")
            # Never forward control characters or execute the tail of a bad line.
            # 不向串口透传控制字符，超长行尾部也不作为新命令执行。
            yield (line.decode("ascii") if char and len(line) <= agent_cli._LIMIT
                   and all(32 <= c <= 126 for c in line) else None)
            data.clear()
        if not char:
            yield "quit"
            return


def _emit(reply):
    print(json.dumps(reply, separators=(",", ":"), allow_nan=False), flush=True)


def _console(vm, deadline):
    # agent_vm has verified USB handoff and console readiness before this callback.
    # 进入回调前已核对 USB 引导交接及串口就绪标记。
    print(agent_vm._READY.decode("ascii"), file=sys.stderr, flush=True)
    for text in _commands(sys.stdin.fileno(), vm.process):
        if text is None:
            _emit(dict(ok=False, error="invalid"))
            continue
        deadline = time.monotonic() + 60
        reply = agent_vm._request(vm.process, deadline, text)
        words = text.split()
        if words in (["quit"], ["paos", "quit"]):
            require(agent_vm._equal(reply, _QUIT), "quit denied")
            require(agent_vm._line(vm.process, deadline) == b"PAOS EXIT agent 0", "guest failed")
            return {}
        require((reply.keys() == {"ok", "data"} and reply["ok"] is True
                 and not agent_vm._equal(reply, _QUIT)) or
                (reply.keys() == {"ok", "error"} and reply["ok"] is False
                 and reply["error"] in agent_cli._ERRORS), "unexpected reply")
        _emit(reply)
    raise RuntimeError("missing quit")


def run(image, session, sha, *, fresh=False):
    require(sys.platform == "linux" and os.geteuid() != 0 and type(fresh) is bool,
            "ordinary Linux user required")
    with ExitStack() as stack:
        fd = shared_vm._image(stack, image, sha, session, recovery_guest._METER, recovery_guest._PIN)
        disk = _disk(stack, session, sha, fresh)
        report = agent_vm._launch(fd, disk, session, _console, interactive=True)
        require(report.get("guest_poweroff") is True, "unclean shutdown")
        _check(disk)
    # A quit receipt is released only after guest poweroff and volume readback.
    # 确认来宾关机并回读卷后，才向操作者返回退出成功。
    _emit(_QUIT)


def main(argv=None):
    parser = core_vm._Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("image", type=Path)
    parser.add_argument("session", type=Path)
    parser.add_argument("--sha256", required=True, action="append")
    parser.add_argument("--fresh", action="store_true", help="create new private session / 新建私有会话")
    try:
        args = parser.parse_args(argv)
        sha, = args.sha256
        run(args.image.absolute(), args.session.absolute(), sha, fresh=args.fresh)
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
        parser.exit(1, "Agent session failed. Check image and session before retrying. "
                    "会话失败，请先检查镜像和会话状态，勿重放命令。\n")


if __name__ == "__main__":
    main()
