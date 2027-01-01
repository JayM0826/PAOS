"""A private, offline QEMU operator console. / 私有离线 QEMU 操作台。"""
import argparse
from contextlib import ExitStack
from hashlib import file_digest
import json
import os
from pathlib import Path
from queue import Empty, Queue
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
from threading import Thread


_DISK_SIZE = 256 << 20
_BUNDLE = ("boot.img", "blank.img", "OVMF_CODE_4M.fd", "OVMF_VARS_4M.fd")


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _file(path):
    info = path.lstat()
    _require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
             f"expected a regular file without links: {path}")
    return info.st_size


def _sha(path):
    _file(path)
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def verify(bundle):
    record = bundle / "SHA256SUMS"
    _require(_file(record) <= 1 << 20, "unexpected checksum format")
    pins = {}
    for line in record.read_text(encoding="utf-8").splitlines():
        match = re.fullmatch(r"([a-f0-9]{64}) [ *](?:\./)?(.+)", line)
        _require(match is not None, "bad checksum line")
        digest, name = match.groups()
        _require(name not in pins, "duplicate checksum")
        pins[name] = digest
    for name in _BUNDLE:
        _require(_sha(bundle / name) == pins.get(name), f"checksum failure: {name}")
    _require(_file(bundle / "blank.img") == _DISK_SIZE, "bad disk size")


def _private(session, stack):
    session.mkdir(mode=0o700, exist_ok=True)
    info = session.stat()
    _require(session.resolve() == session and session.is_dir(), "invalid session directory")
    if os.name == "posix":
        _require(info.st_uid == os.geteuid() and not info.st_mode & 0o077, "private directory required")
    path = session / "lock"
    if path.exists() or path.is_symlink():
        _file(path)
    lock = stack.enter_context(path.open("a+b"))
    if os.name == "nt":
        import msvcrt
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def _machine(bundle, session, scratch):
    def arg(path):
        return str(path).replace(",", ",,")

    disk = session / "state.img"
    if not disk.exists() and not disk.is_symlink():
        # Publish a complete disk only. Never reset an existing session on error.
        # 只在复制完整后发布。失败不重置旧会话。
        temp = scratch / "initial.img"
        shutil.copyfile(bundle / "blank.img", temp)
        _require(_sha(temp) == _sha(bundle / "blank.img"), "incomplete disk")
        temp.rename(disk)
    _require(_file(disk) == _DISK_SIZE, "invalid session disk")
    vars_file = scratch / "vars.fd"
    shutil.copyfile(bundle / "OVMF_VARS_4M.fd", vars_file)
    return ["qemu-system-x86_64", "-no-user-config", "-machine", "q35,accel=tcg",
            "-cpu", "max", "-m", "1536", "-smp", "2", "-nic", "none",
            "-smbios", "type=1,manufacturer=QEMU,serial=PAOS-DP420",
            "-no-reboot", "-display", "none", "-monitor", "none",
            "-serial", f"file:{scratch / 'guest.log'}",
            "-drive", f"if=pflash,format=raw,readonly=on,file={arg(bundle / 'OVMF_CODE_4M.fd')}",
            "-drive", f"if=pflash,format=raw,file={arg(vars_file)}",
            "-device", "qemu-xhci,id=xhci",
            "-drive", f"if=none,id=boot,format=raw,readonly=on,file={arg(bundle / 'boot.img')}",
            "-device", "usb-storage,bus=xhci.0,drive=boot,bootindex=1",
            "-drive", f"if=none,id=data,format=raw,file={arg(disk)}",
            "-device", "virtio-blk-pci,drive=data,serial=paos-dp420",
            "-device", "virtio-serial-pci", "-chardev", "stdio,id=preview,signal=off",
            "-device", "virtserialport,chardev=preview,name=org.paos.preview"]


def _prepare(args, stack):
    _require(args and all(isinstance(a, str) and "\0" not in a for a in args), "expected string arguments")
    op = args[0]
    source, size = None, 0
    if op in ("install", "update", "put"):
        put = op == "put"
        _require(len(args) == (4 if put else 3), "put SCOPE NAME FILE or install/update FILE SHA256")
        path = Path(args[3] if put else args[1])
        size = _file(path)
        _require(size <= (524288 if put else 64 << 20), "payload too large")
        source = stack.enter_context(path.open("rb"))
        if not put:
            _require(re.fullmatch("[a-f0-9]{64}", args[2]) and
                     file_digest(source, "sha256").hexdigest() == args[2],
                     "the package must match the reviewed SHA256")
            source.seek(0)
        args = [*(args[:3] if put else (op, args[2])), str(size)]
    if op == "logs":
        args = ["history", *args[1:]]
    line = json.dumps(args, separators=(",", ":")).encode("ascii")
    _require(len(line) <= 4096, "request too long")
    return line + b"\n", source, size


class Console:
    """One synchronous owner. Never retry a command after an uncertain reply.
    同步单操作者。结果不明时禁止重试。
    """

    def __init__(self, bundle_dir, session_dir):
        self.bundle = Path(bundle_dir).resolve(strict=True)
        self.session = Path(session_dir).absolute()
        self._stack = ExitStack()
        self._proc = None
        self._ready = False

    def __enter__(self):
        try:
            verify(self.bundle)
            _private(self.session, self._stack)
            scratch = Path(tempfile.mkdtemp(prefix="boot-", dir=self.session))
            # Keep diagnostics private. Remove only this boot's firmware copy.
            # 保留私有启动日志，仅移除本次固件副本。
            self._stack.callback((scratch / "vars.fd").unlink, missing_ok=True)
            stderr = self._stack.enter_context((scratch / "qemu.log").open("wb"))
            args = _machine(self.bundle, self.session, scratch)
            self._proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr)
            self._stack.callback(self._close)
            _require(self._exchange(b"", None, 0, 300) == b"READY\n", "no preview handshake")
            self._ready = True
            return self
        except BaseException:
            self._stack.close()
            raise

    def _close(self):
        proc = self._proc
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=20)
        proc.stdin.close()
        proc.stdout.close()

    def _exchange(self, line, source, size, timeout):
        proc = self._proc
        result = Queue()

        def transfer():
            try:
                if line:
                    proc.stdin.write(line)
                    left = size
                    while left:
                        chunk = source.read(min(65536, left))
                        _require(chunk, "short payload")
                        proc.stdin.write(chunk)
                        left -= len(chunk)
                    proc.stdin.flush()
                result.put(proc.stdout.readline((2 << 20) + 2))
            except Exception as exc:
                result.put(exc)

        Thread(target=transfer, daemon=True).start()
        try:
            answer = result.get(timeout=timeout)
        except Empty as exc:
            proc.kill()
            raise TimeoutError("QEMU timeout. Check state before resuming.") from exc
        if isinstance(answer, Exception):
            raise answer
        _require(answer.endswith(b"\n") and len(answer) <= (2 << 20) + 1,
                 "lost guest reply. Check state before resuming.")
        return answer

    def call(self, *args):
        _require(self._ready, "session is closed")
        with ExitStack() as stack:
            request = _prepare(args, stack)
            self._ready = False
            reply = json.loads(self._exchange(*request, timeout=180).decode("utf-8"))
            _require(type(reply) is dict and type(reply.get("ok")) is bool and
                     set(reply) == {"ok", "data" if reply["ok"] else "error"}, "invalid guest reply")
            if args == ("quit",) and reply["ok"]:
                _require(self._proc.wait(timeout=60) == 0, "guest shutdown failed")
            else:
                self._ready = True
            return reply

    def __exit__(self, kind, value, traceback):
        try:
            if self._ready:
                _require(self.call("quit")["ok"], "quit rejected")
        finally:
            self._stack.close()


def split(line):
    lexer = shlex.shlex(line, posix=True)
    lexer.whitespace_split = True
    lexer.escape = ""
    lexer.commenters = ""
    return list(lexer)


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, prog="paos.py console")
    parser.add_argument("bundle")
    parser.add_argument("session")
    args = parser.parse_args(argv[1:])
    with Console(args.bundle, args.session) as vm:
        if argv[0] == "desktop":
            import desktop
            from controller import Controller
            desktop.launch(Controller(vm))
            return 0
        if argv[0] == "wire":
            print("READY", flush=True)
            for raw in sys.stdin:
                args = json.loads(raw)
                _require(isinstance(args, list) and args, "expected arguments")
                try:
                    result = vm.call(*args)
                except (ValueError, OSError):
                    if not vm._ready:
                        raise
                    result = dict(ok=False, error="invalid local input")
                print(json.dumps(result), flush=True)
                if args == ["quit"]:
                    break
            return 0
        from controller import Controller
        controller = Controller(vm)
        print("READY", file=sys.stderr, flush=True)
        for line in sys.stdin:
            if not line.strip():
                continue
            command = line.strip()
            reply = vm.call("quit") if command == "quit" else controller.execute(line)
            print(json.dumps(reply), flush=True)
            if not reply["ok"] and not sys.stdin.isatty():
                return 1
            if command == "quit":
                break
    return 0
