"""Bounded USB input and fresh one-shot consent in the x86_64 Linux guest.
x86_64 Linux 来宾中的有界 USB 输入与单次确认。
"""
import fcntl
import os
import re
import select
import stat
import struct
import time

from . import panel


_QUERIES = {"compare device memory": "compare", "show memory usage": "show"}
_KEYS = {57: " "}
for _start, _row in ((16, "qwertyuiop"), (30, "asdfghjkl"), (44, "zxcvbnm")):
    _KEYS.update(enumerate(_row, _start))
_ENTER, _YES = 28, 21
_EVENT = struct.Struct("<qqHHi")  # Linux input_event on x86_64
_GRAB, _SET_CLOCK = 0x40044590, 0x400445A0
_USB = 3


def _require(ok):
    if not ok:
        raise PermissionError("input refused")


def _get(fd, op, length):
    # _IOC(_IOC_READ, 'E', op, length) from linux/input.h
    return fcntl.ioctl(fd, 0x80004500 | (length << 16) | op, bytes(length))


def _open_keyboard():
    # Only PID 1 grants this user read access to the virtual USB keyboard.
    # 仅初始进程可将虚拟 USB 键盘的读取权限交给此账号。
    _require(os.geteuid() == 1101)
    candidates = []
    with os.scandir("/dev/input") as nodes:
        for n, node in enumerate(nodes):
            _require(n < 64)
            if re.fullmatch(r"event[0-9]{1,4}", node.name):
                info = node.stat(follow_symlinks=False)
                if info.st_uid == 1101:
                    candidates.append((node.path, info))
    _require(len(candidates) == 1)
    path, before = candidates[0]
    _require(before.st_mode == stat.S_IFCHR | 0o400)
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        after = os.fstat(fd)
        _require(os.path.samestat(before, after)
                 and after.st_uid == 1101 and after.st_mode == before.st_mode)
        bus, *_ = struct.unpack("<4H", _get(fd, 0x02, 8))
        keys = int.from_bytes(_get(fd, 0x21, 96), "little")
        _require(bus == _USB and all(keys & (1 << k) for k in (*_KEYS, _ENTER)))
        fcntl.ioctl(fd, _GRAB, 1)
        fcntl.ioctl(fd, _SET_CLOCK, struct.pack("<i", time.CLOCK_MONOTONIC))
        return fd
    except BaseException:
        os.close(fd)
        raise


def _now():
    return time.monotonic_ns() // 1000


def _neutral(fd):
    # EVIOCGKEY and EVIOCGLED. Do not inherit a held key or Caps Lock.
    # 不继承按住的按键或大写锁定状态。
    _require(not any(_get(fd, 0x18, 96)) and not (_get(fd, 0x19, 8)[0] & 2))


def _arm(fd):
    # Drain only after the complete page is visible. Fail on a continuous flood.
    # 画面绘制完成后才清空旧输入，持续涌入事件时拒绝确认。
    for _ in range(128):
        try:
            _require(len(os.read(fd, _EVENT.size)) == _EVENT.size)
        except BlockingIOError:
            _neutral(fd)
            return _now() + 1
    raise PermissionError("input overflow")


def _stroke(fd, armed, deadline):
    """One press and matching release ending at SYN_REPORT. / 单键按下、释放和同步。"""
    pressed = None
    released = False
    for _ in range(16):
        left = deadline - _now()
        _require(left > 0 and select.select([fd], [], [], left / 1_000_000)[0])
        data = os.read(fd, _EVENT.size)
        _require(len(data) == _EVENT.size)
        sec, usec, kind, code, value = _EVENT.unpack(data)
        _require(0 <= usec < 1_000_000 and armed <= sec * 1_000_000 + usec <= _now() < deadline)
        if kind == 0:  # EV_SYN
            _require(code == 0)  # Reject SYN_DROPPED. / 丢帧即拒绝。
            if released:
                return pressed
        elif kind == 4 and code == 4:  # MSC_SCAN
            continue
        else:
            _require(kind == 1 and not released)
            if pressed is None:
                _require(value == 1)
                pressed = code
            else:
                _require(value == 0 and code == pressed)
                released = True
    raise PermissionError("incomplete keystroke")


def _interact(fd):
    panel.show("QUERY")
    armed = _arm(fd)
    print("ASSIST QUERY", flush=True)
    text = ""
    while True:
        code = _stroke(fd, armed, armed + 45_000_000)
        if code == _ENTER:
            _require(text in _QUERIES)
            break
        _require(code in _KEYS)
        text += _KEYS[code]
        _require(any(q.startswith(text) for q in _QUERIES))
        # Coalesce redraws while the emulator has queued more keys.
        # 输入快于画面刷新时合并绘制。
        if not select.select([fd], [], [], 0)[0]:
            panel.show("QUERY", text)

    panel.show("CONFIRM", text)
    armed = _arm(fd)
    print("ASSIST CONFIRM " + _QUERIES[text], flush=True)
    _require(_stroke(fd, armed, armed + 30_000_000) == _YES)
    _neutral(fd)
    _require(not select.select([fd], [], [], 0)[0])
    return text


def confirm() -> str:
    """Return one approved public query, never a permission to read devices.
    只返回已确认的公开语句，设备访问权限须另行核验。
    """
    try:
        fd = _open_keyboard()
        try:
            return _interact(fd)
        finally:
            os.close(fd)  # Also releases EVIOCGRAB. / 同时释放独占读取。
    except (OSError, ValueError, struct.error):
        pass
    raise PermissionError("keyboard request denied")
