"""Drive an approved, private assistant trial. / 驱动一次获批的隔离助理实验。"""

import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

from ..constellation.machines import MIB, local, reap, require
from ..fabric import enroll, run as fabric
from ..indicator.link import firmware
from . import evidence, panel_check


QUERIES = {"compare device memory": "compare", "show memory usage": "show"}
DEFAULT = "compare device memory"
STATE_SIZE = 32 * MIB


def fresh_volume(stack, private):
    """The formatter accepts only our own new anonymous RAM file.
    格式化目标只能是函数内部新建的匿名内存文件。
    """
    handle = stack.enter_context(os.fdopen(os.memfd_create("assistant-state"), "w+b"))
    fd = handle.fileno()
    os.ftruncate(fd, STATE_SIZE)
    seed = private / "seed"
    seed.mkdir(mode=0o755)
    seed.chmod(0o755)
    marker = seed / "PAOS-ASSIST-60"
    with marker.open("xb") as stream:
        stream.write(b"PAOS-ASSIST-60\n")
        os.fchmod(stream.fileno(), 0o644)
    subprocess.run(
        ["/usr/sbin/mkfs.ext4", "-q", "-L", "PAOSSTATE", "-E",
         "root_owner=0:0,nodiscard,lazy_itable_init=0,lazy_journal_init=0",
         "-d", str(seed), f"/proc/self/fd/{fd}"],
        pass_fds=(fd,), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL, env={"PATH": os.defpath, "LC_ALL": "C"},
        timeout=20, check=True)
    require(os.fstat(fd).st_size == STATE_SIZE, "unexpected state size")
    return fd


def storage(fd):
    return ["-drive", f"if=none,id=state,format=raw,file=/proc/self/fd/{fd}",
            "-device", "virtio-blk-pci,drive=state,serial=paos-assist-60"]


def press(control, key):
    control.execute("send-key", keys=[{"type": "qcode", "data": key}], **{"hold-time": 50})
    time.sleep(0.15)


class Trial(fabric.Lab):
    # Each cold boot gets its own host deadline. Guest timeouts stay unchanged.
    # 每轮冷启动单独计算宿主收集时限，来宾端时限不变。
    COLLECT_SECONDS = 360

    def __init__(self, stack, folder, output, state, query, cut):
        super().__init__(stack, folder, output, False)
        require(type(query) is str and query in QUERIES and type(cut) is bool, "invalid scenario")
        self.state, self.query, self.cut = state, query, cut
        self.phase, self.winner = "query", None
        self.killed = False

    def launch_guest(self, role, args, root, fds):
        if role == "desktop":
            args = args + storage(self.state)
            fds = [*fds, self.state]
            if self.cut:
                args += ["-fw_cfg", "name=opt/paos/cut,string=1"]
        return super().launch_guest(role, args, root, fds)

    def check_exit(self, role, code, done):
        if role == "desktop" and self.cut:
            require(self.killed and not done and code == -signal.SIGKILL, "missing hard stop")
        else:
            super().check_exit(role, code, done)

    def screen(self, role, phase, text=""):
        # Never retype a command or repeat user approval on a stale frame.
        # 只重新读取画面，绝不重复输入命令或确认。
        name = phase.lower() + ".ppm"
        deadline = time.monotonic() + 2
        for attempt in range(8):
            self.control[role].execute("screendump", filename=name)
            path = self.folder / role / name
            require(0 < local(path) <= panel_check.MAX_BYTES, "invalid screenshot size")
            data = path.read_bytes()
            try:
                panel_check.check_bytes(data, phase, text)
            except panel_check.PendingFrame:
                if attempt == 7 or time.monotonic() >= deadline:
                    with (self.output / ("rejected-" + name)).open("xb") as out:
                        out.write(data)
                    raise RuntimeError("display not ready " + phase) from None
                time.sleep(0.1)
                continue
            with (self.output / name).open("xb") as out:
                out.write(data)
            return

    def react(self, role, line):
        if role == "edge" and line == "FABRIC UART ready":
            super().react(role, line)
        if role == "desktop" and line == "ASSIST QUERY":
            require(self.phase == "query", "unexpected query")
            self.screen(role, "QUERY")
            for ch in self.query:
                press(self.control[role], "spc" if ch == " " else ch)
            press(self.control[role], "ret")
            self.phase = "confirm"
        elif role == "desktop" and line.startswith("ASSIST CONFIRM "):
            require(self.phase == "confirm" and line == "ASSIST CONFIRM " + QUERIES[self.query],
                    "unexpected confirmation")
            self.screen(role, "CONFIRM", self.query)
            press(self.control[role], "y")
            self.phase = "commit"
        elif role == "desktop" and line.startswith("ASSIST COMMIT "):
            winner = line.removeprefix("ASSIST COMMIT ")
            require(self.phase == "commit" and winner in fabric.ROLES, "unexpected commit")
            self.winner = winner
            if self.cut:
                self.guests[role].kill()
                self.killed = True
                self.phase = "resume"
            else:
                self.phase = "result"
        elif role == "desktop" and line.startswith("ASSIST RESULT "):
            require(self.phase == "result" and line == "ASSIST RESULT " + str(self.winner),
                    "unexpected result")
            self.screen(role, "RESULT", self.winner)
            self.phase = "resume"
        elif role == "resume" and line.startswith("ASSIST RESUME "):
            require(self.phase == "resume" and line == "ASSIST RESUME " + str(self.winner),
                    "unexpected restored receipt")
            self.screen(role, "RESUME", self.winner)
            self.phase = "done"

    def restore(self, usb):
        # A fresh VM, fresh firmware variables and the original public CA only.
        # 全新虚拟机和固件变量，仅保留首轮公开 CA，禁止接入网卡。
        require(self.phase == "resume" and self.killed == self.cut, "first boot incomplete")
        root = self.folder / "resume"
        root.mkdir(mode=0o700)
        (root / "vars.fd").write_bytes((fabric.OVMF / "OVMF_VARS_4M.fd").read_bytes())
        (root / "ca.crt").write_bytes((self.folder / "desktop" / "ca.crt").read_bytes())
        host, guest = fabric.pair(self.stack)
        args = fabric.usb_command("resume", usb, guest.fileno())
        args += ["-nic", "none", "-fw_cfg", "name=opt/paos/ca.crt,file=ca.crt"]
        proc = fabric.launch(self.stack, args + storage(self.state), root,
                             [usb, self.state, guest.fileno()])
        guest.close()
        self.control["resume"] = fabric.Control(self.stack, host)
        self.collect({"resume": proc})
        require(self.phase == "done", "missing resume display")

    def exercise(self, usb, elf):
        self.boot(usb, elf)
        self.collect(self.guests)
        require(self.micro is not None and self.micro.poll() is None, "no live Micro")
        reap(self.micro)
        self.micro = None
        self.restore(usb)


def run(image, micro, output, *, approve, cut=False, query=DEFAULT):
    require(approve is True, "explicit --approve required")
    require(type(query) is str and query in QUERIES and type(cut) is bool, "invalid scenario")
    require(sys.platform == "linux" and os.geteuid() != 0, "use an ordinary Linux account")
    local(output, directory=True)
    require(not any(output.iterdir()), "expected empty output directory")
    with ExitStack() as stack:
        usb = fabric.checked_usb(stack, image)
        elf = stack.enter_context(os.fdopen(os.memfd_create("indicator"), "wb"))
        elf.write(firmware(micro))
        elf.seek(0)
        root = Path(stack.enter_context(tempfile.TemporaryDirectory(dir="/dev/shm"))).resolve()
        enroll.provision(root, approve=approve)
        enrollment = hashlib.sha256((root / "desktop" / "ca.crt").read_bytes()).hexdigest()[:16]
        state = fresh_volume(stack, root)
        Trial(stack, root, output, state, query, cut).exercise(usb, elf.fileno())
    report = evidence.check(output, cut=cut)
    require(report["enrollment"] == enrollment, "evidence differs from this enrollment")
    require(report["query"] == QUERIES[query], "evidence differs from the requested query")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("image", type=Path)
    parser.add_argument("micro", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--approve", action="store_true", required=True)
    parser.add_argument("--cut", action="store_true")
    parser.add_argument("--query", choices=tuple(QUERIES), default=DEFAULT)
    args = parser.parse_args(argv)
    try:
        report = run(**vars(args))
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as exc:
        reason = str(exc) if isinstance(exc, (RuntimeError, evidence.RecordingError)) else type(exc).__name__
        print("Assistant trial failed / 助理联验失败 · " + reason, file=sys.stderr)
        return 1
    print(json.dumps(report, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
