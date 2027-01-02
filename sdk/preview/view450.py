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

KEYS = "12grvhqt"
TEXT = "abcdefghijklmnopqrstuvwxyz "
SPECIAL = {"\b": "backspace", "\r": "ret", " ": "spc", "\x1b": "esc"}
TK_KEYS = {"escape": "\x1b", "return": "\r", "kp_enter": "\r", "space": " ", "backspace": "\b"}
EDIT = {"EDIT", "INVALID"}
HOME = {"READY", "BACK", "SELECTED", "DONE", "GRANTED", "DENIED", "REVOKED", "HISTORY"}
BUTTONS = {"1": "资源 1", "2": "进程 2", "r": "运行 R", "h": "历史 H", "v": "撤权 V",
           "t": "任务 T", "\r": "预览 ↵", "\x1b": "返回 Esc", "q": "关机 Q"}


def display_mode(previous, state, refreshing):
    # A refresh repeats the guest event, not a new key. / 刷新重复上一事件。
    if state == "IGNORED" and (previous == "FAILED" or (refreshing and previous == "READY")):
        return "READY"
    return state


def controls(mode):
    # No mouse shortcuts for grants or delegation. / 手动授权及委托只接受键盘。
    if mode in HOME:
        return "12rhvtq"
    if mode in EDIT:
        return "\r\x1b"
    if mode in ("PLAN", "RESULT", "FAILED", "IGNORED"):
        return "\x1b"
    return ""


TEST = (("READY", "1"), ("SELECTED", "r"), ("DENIED", "g"), ("GRANTED", "r"), ("DONE", "h"), ("HISTORY", "v"),
        ("REVOKED", "2"), ("SELECTED", "g"), ("GRANTED", "r"), ("DONE", "t"),
        *(("EDIT", key) for key in "memory\r"),
        ("PLAN", "y"), ("RESULT", "\x1b"), ("BACK", "ime"))
SAMPLE = "内存和进程"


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
                time.sleep(.04 if state == b"EDIT" else .2)
                command(stream, "screendump", filename=frame.name)
                data = frame.read_bytes()
                sys.stdout.buffer.write(state + b" " + str(len(data)).encode() + b"\n" + data)
                sys.stdout.buffer.flush()
                key = os.read(0, 1)
                if not key:
                    return
                if key == b".":
                    continue
                char = key.decode("ascii")
                require(char in KEYS + TEXT or char in SPECIAL, "unknown key")
                command(stream, "send-key", keys=[dict(type="qcode", data=SPECIAL.get(char, char))])
                state = marker(30)
                if state == b"EXIT":
                    require(state == b"EXIT" and proc.wait(timeout=60) == 0, "shutdown failed")
                    return


def view(distribution, check):
    import tkinter as tk
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        from pinyin import encode
    finally:
        sys.path.pop(0)
    require(os.name == "nt" and re.fullmatch("[A-Za-z0-9._-]+", distribution),
            "specify an installed WSL distribution")
    if check:
        expected = TEST + (("EDIT", None),) * (len(encode(SAMPLE)) + 1) + (
            ("PLAN", "y"), ("RESULT", "\x1b"), ("BACK", "q"))
    root = tk.Tk()
    if check:
        root.withdraw()
    root.title("PAOS Full   /   USB · RAM")
    label = tk.Label(root, text="Starting PAOS…   正在启动", bg="#07121e", fg="#e7f3ff",
                     font=("Segoe UI", 17), padx=20, pady=20)
    label.pack()
    toolbar = tk.Frame(root, bg="#12253a", padx=5, pady=3)
    toolbar.pack(fill="x")
    bar = tk.Frame(root, bg="#12253a", padx=10, pady=8)
    bar.pack(fill="x")
    tk.Label(bar, text="中文任务", fg="#e7f3ff", bg="#12253a").pack(side="left")
    goal = tk.Entry(bar, width=18, font=("Microsoft YaHei UI", 11))
    goal.pack(side="left", padx=8, fill="x", expand=True)
    hint = tk.StringVar(value="例：内存和进程")
    tk.Label(bar, textvariable=hint, width=22, fg="#9debd3", bg="#12253a").pack(side="right")
    label.focus_set()
    label.bind("<Button-1>", lambda _: label.focus_set())
    bundle = Path(__file__).resolve().parents[1]
    args = [str(Path(os.environ["SystemRoot"]) / "System32/wsl.exe"), "-d", distribution,
            "--exec", "python3", "-IB", "sdk/view450.py", "--worker"]
    frames = Queue()
    pending = True
    refreshing = False
    queued = []
    mode = "BOOT"
    editing = False
    composing = False
    held = set()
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
            nonlocal pending, closing, refreshing, editing
            if closing or len(key) != 1:
                return
            if pending:
                # Buffer text only until Enter or Escape. Never queue consent.
                # 输入缓存仅至回车或退出，不跨提示预存授权。
                if editing and key in TEXT + "\b\r\x1b":
                    if len(queued) >= 128:
                        root.bell()
                        return
                    queued.append(key)
                    if key in "\r\x1b":
                        editing = False
                elif refreshing and not queued and key not in ".gy":
                    queued.append(key)
                    editing = key == "t" and mode not in ("PLAN", "RESULT")
                return
            if key != ".":
                if mode in EDIT:
                    if key not in TEXT + "\b\r\x1b":
                        return
                    editing = key not in "\r\x1b" and (not queued or queued[-1] not in ("\r", "\x1b"))
                elif mode == "PLAN":
                    if key not in "y\x1b":
                        return
                elif mode in ("RESULT", "FAILED", "IGNORED"):
                    if key != "\x1b":
                        return
                elif key in KEYS:
                    editing = key == "t" and (not queued or queued[-1] not in ("\r", "\x1b"))
                    closing = key == "q"
                else:
                    return
            if key != ".":
                update_controls("")
            pending = True
            refreshing = key == "."
            proc.stdin.write(key.encode("ascii"))
            proc.stdin.flush()

        def submit():
            nonlocal composing
            if (pending and not refreshing) or queued or composing or closing:
                hint.set("请等待画面更新")
                return
            if mode not in HOME:
                hint.set("请先按 Esc 返回应用")
                return
            try:
                phrase = encode(goal.get())
            except ValueError:
                hint.set("暂不支持，请试内存和进程")
                return
            require(1 <= len(phrase) <= 48 and all(c in TEXT for c in phrase), "invalid conversion")
            # Submit a draft only. The guest must render PLAN before a fresh Y.
            # 仅送审，来宾显示计划后才接收新的 Y 授权按键。
            label.focus_set()
            composing = True
            goal.configure(state="disabled")
            hint.set("正在输入，请稍候")
            send("t")
            queued.extend(phrase + "\r")

        review = tk.Button(bar, text="预览计划", command=submit, bg="#74f2c6",
                           fg="#081321", relief="flat", padx=10, pady=3)
        review.pack(side="left")

        def click(key):
            if closing or composing or queued or (pending and not refreshing) or key not in controls(mode):
                return
            label.focus_set()
            send(key)

        buttons = {}
        for key, caption in BUTTONS.items():
            button = tk.Button(toolbar, text=caption, command=lambda k=key: click(k),
                               takefocus=False, relief="flat", bg="#213c56", fg="#ebf5ff",
                               disabledforeground="#8fa6bd", padx=4, pady=4)
            button.pack(side="left", padx=2, expand=True, fill="x")
            buttons[key] = button

        def update_controls(state):
            active = controls(state)
            for key, button in buttons.items():
                button.configure(state="normal" if key in active else "disabled")
            review.configure(state="normal" if state in HOME else "disabled")

        update_controls("")

        def press(event):
            name = event.keysym.lower()
            key = TK_KEYS.get(name, name)
            if event.widget == goal:
                held.add(name)
                if key == "\x1b":
                    label.focus_set()
                return
            if composing or (event.widget != label and key in ("g", "y")):
                held.add(name)
                return
            if name in held and (mode not in EDIT or key in "\r\x1b"):
                return
            held.add(name)
            send(key)

        def poll():
            nonlocal pending, count, finished, refreshing, mode, editing, composing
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
            if image.width() > root.winfo_screenwidth() or image.height() + 180 > root.winfo_screenheight():
                image = image.subsample(2)
            label.configure(image=image, padx=0, pady=0)
            label.image = image
            if state not in EDIT:
                if not refreshing:
                    queued.clear()
                editing = False
            else:
                editing = not queued or queued[-1] not in ("\r", "\x1b")
            mode = display_mode(mode, state, refreshing)
            if composing and not refreshing and state != "EDIT":
                composing = False
                queued.clear()
                goal.configure(state="normal")
                hint.set("核对后按 Y，Esc 取消" if state == "PLAN" else "请核对输入并按 Esc 返回")
            elif state == "BACK":
                hint.set("例：内存和进程")
            elif state == "RESULT":
                hint.set("按 Esc 返回应用")
            elif mode == "DENIED":
                hint.set("按 G 授权 5 分钟，再运行")
            elif mode == "PLAN":
                hint.set("核对后按 Y，Esc 取消")
            elif mode in HOME and not refreshing:
                hint.set("例：内存和进程")
            pending = refreshing = False
            update_controls(mode if not composing and not queued else "")
            if check:
                event, key = expected[count]
                require(event == state and image.width() >= 320, "unexpected guest state")
                fingerprints.add(sha256(data).digest())
                count += 1
                if key == "ime":
                    goal.insert(0, SAMPLE)
                    review.invoke()
                    require(composing and queued[-1] == "\r", "IME review not started")
                elif key is None:
                    require(composing and queued, "incomplete IME draft")
                    send(queued.pop(0))
                elif key in controls(mode):
                    buttons[key].invoke()
                    require(pending, "toolbar command not sent")
                else:
                    send(key)
            else:
                if queued:
                    send(queued.pop(0))
                else:
                    root.after(1000, refresh, count)
                count += 1
            root.after(30, poll)

        def refresh(previous):
            if count == previous + 1 and mode not in EDIT | {"PLAN", "RESULT"}:
                send(".")

        root.report_callback_exception = lambda *err: root.quit()
        root.bind("<KeyPress>", press)
        root.bind("<KeyRelease>", lambda e: held.discard(e.keysym.lower()))
        # Keep held grant keys blocked across focus changes until release.
        # 跨焦点切换时仍需松开授权键，再重新按下。
        root.bind("<FocusOut>", lambda e: held.intersection_update({"g", "y"}))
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
            require(finished and proc.returncode == 0 and count == len(expected)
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
