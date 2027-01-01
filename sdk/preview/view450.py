"""RAM-only Windows viewer for Full via WSL. / 仅转发画面和按键的 Windows 窗口。"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
from queue import Empty, Queue
import re
import select
import socket
import subprocess
import sys
import tempfile
from threading import Thread
import time

KEYS = "12grvhq"
TEST = (("READY", "r"), ("DENIED", "g"), ("GRANTED", "r"), ("DONE", "v"),
        ("REVOKED", "2"), ("SELECTED", "g"), ("GRANTED", "r"), ("DONE", "q"))


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def worker():
    require(os.name == "posix" and os.geteuid() != 0, "use ordinary WSL user")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import native_vm
    bundle = Path.cwd()
    native_vm.live.verify(bundle)
    with tempfile.TemporaryDirectory(prefix="paos-view-") as folder:
        work = Path(folder)
        args = native_vm.machine(bundle, work, work, False, True)
        with subprocess.Popen(args, cwd=work, stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL) as proc:
            try:
                run_qmp(proc, work, native_vm.command)
                native_vm.clean_exit(work)
            finally:
                if proc.poll() is None:
                    proc.kill()


def run_qmp(proc, work, command):
    serial = work / "guest.log"
    cursor = 0

    def marker(timeout):
        nonlocal cursor
        deadline = time.monotonic() + timeout
        while proc.poll() is None and time.monotonic() < deadline:
            raw = serial.read_bytes() if serial.exists() else b""
            event = re.search(rb"(?m)^PAOS450 ([A-Z]+) history=\d+\r?\n", raw[cursor:])
            if event:
                cursor += event.end()
                return event[1]
            if select.select([0], [], [], .1)[0] and not os.read(0, 1):
                raise EOFError("viewer closed")
        raise RuntimeError("guest did not acknowledge input")

    state = marker(300)
    require(state == b"READY", "unexpected guest startup")
    frame = work / "desktop.ppm"
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(10)
        client.connect(str(work / "check.sock"))
        with client.makefile("rwb") as stream:
            require("QMP" in json.loads(stream.readline(65536)), "no QMP")
            command(stream, "qmp_capabilities")
            while True:
                time.sleep(.2)
                command(stream, "screendump", filename=frame.name)
                data = frame.read_bytes()
                sys.stdout.buffer.write(state + b" " + str(len(data)).encode() + b"\n" + data)
                sys.stdout.buffer.flush()
                key = os.read(0, 1)
                if not key:
                    return
                if key == b".":
                    continue
                require(key.decode("ascii") in KEYS, "unknown key")
                command(stream, "send-key", keys=[dict(type="qcode", data=key.decode())])
                state = marker(30)
                if key == b"q":
                    require(state == b"EXIT" and proc.wait(timeout=60) == 0, "shutdown failed")
                    return


def view(distribution, check):
    import tkinter as tk
    require(os.name == "nt" and re.fullmatch("[A-Za-z0-9._-]+", distribution),
            "specify an installed WSL distribution")
    root = tk.Tk()
    if check:
        root.withdraw()
    root.title("PAOS Full   /   USB · RAM")
    label = tk.Label(root, text="Starting PAOS…   正在启动", bg="#07121e", fg="#e7f3ff",
                     font=("Segoe UI", 17), padx=20, pady=20)
    label.pack()
    bundle = Path(__file__).resolve().parents[1]
    args = [str(Path(os.environ["SystemRoot"]) / "System32/wsl.exe"), "-d", distribution,
            "--exec", "python3", "-IB", "sdk/view450.py", "--worker"]
    frames = Queue()
    pending = True
    refreshing = False
    queued = None
    closing = False
    count = 0
    fingerprints = set()
    finished = False
    with subprocess.Popen(args, cwd=bundle, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        def receive():
            try:
                while line := proc.stdout.readline(128):
                    state, size = line.split()
                    require(0 < int(size) <= 32 << 20, "oversized frame")
                    ppm = proc.stdout.read(int(size))
                    require(len(ppm) == int(size) and ppm.startswith(b"P6"), "bad frame")
                    frames.put((state.decode("ascii"), ppm))
            finally:
                frames.put(None)

        def send(key):
            nonlocal pending, closing, refreshing, queued
            if refreshing and queued is None and len(key) == 1 and key in KEYS:
                queued = key
                return
            if not pending and not closing and len(key) == 1 and key in KEYS + ".":
                pending = True
                refreshing = key == '.'
                closing = key == "q"
                proc.stdin.write(key.encode())
                proc.stdin.flush()

        def poll():
            nonlocal pending, count, finished, refreshing, queued
            try:
                message = frames.get_nowait()
            except Empty:
                root.after(30, poll)
                return
            if message is None:
                finished = closing
                root.quit()
                return
            state, data = message
            image = tk.PhotoImage(data=data, format="PPM")
            if image.width() > root.winfo_screenwidth() or image.height() + 90 > root.winfo_screenheight():
                image = image.subsample(2)
            label.configure(image=image, padx=0, pady=0)
            label.image = image
            pending = refreshing = False
            if check:
                event, key = TEST[count]
                require(event == state and image.width() >= 320, "unexpected guest state")
                fingerprints.add(sha256(data).digest())
                count += 1
                send(key)
            else:
                if queued is not None:
                    send(queued)
                    queued = None
                else:
                    root.after(1000, refresh, count)
                count += 1
            root.after(30, poll)

        def refresh(previous):
            if count == previous + 1:
                send(".")

        root.report_callback_exception = lambda *err: root.quit()
        root.bind("<KeyPress>", lambda e: send(e.keysym.lower()))
        root.protocol("WM_DELETE_WINDOW", root.quit)
        Thread(target=receive, daemon=True).start()
        root.after(30, poll)
        if check:
            root.after(420000, root.quit)
        try:
            root.mainloop()
        finally:
            root.destroy()
            proc.stdin.close()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
        if check:
            require(finished and proc.returncode == 0 and count == len(TEST)
                    and len(fingerprints) >= 4, "viewer check failed")
            print("PASS Windows Tk + WSL native RAM desktop", count, "frames")
        elif proc.returncode:
            raise RuntimeError("viewer stopped unexpectedly")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--distribution", default="PAOS-Lab")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    options = parser.parse_args()
    if options.worker:
        worker()
    else:
        view(options.distribution, options.check)
