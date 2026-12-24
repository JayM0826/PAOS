"""Optional Full task viewer. The service remains the sole task owner.
Full 可选任务界面。任务状态始终由服务管理。
"""
from contextlib import closing
import os
from pathlib import Path
import re
import select

from .raster import Canvas


_PAPER, _INK, _MUTED = 0xEEF3F4, 0x102D3C, 0x496374
_WHITE, _TEAL, _MINT, _ALERT = 0xFFFFFF, 0x006B64, 0x7AE6CA, 0xAE421E
_ACTIONS = {"draft": {"g": "approve", "x": "revoke"}, "approved": {"r": "run", "x": "revoke"},
            "done": {}, "revoked": {}, "uncertain": {}}
_PAGE = 6


def _tasks(dispatch):
    reply = dispatch({"op": "task.list"})
    if type(reply) is not dict or reply.keys() != {"ok", "data"} or reply["ok"] is not True:
        raise ValueError("task list unavailable")
    tasks = reply.get("data")
    if type(tasks) is not list or len(tasks) > 128:
        raise ValueError("invalid task list")
    rows = []
    seen = set()
    for task in tasks:
        if type(task) is not dict or task.keys() != {"id", "name", "cap", "status", "result"}:
            raise ValueError("invalid task")
        n, cap, name = task.get("id"), task.get("cap"), task.get("name")
        status, result = task.get("status"), task.get("result")
        if (type(n) is not int or not 1 <= n <= 128 or n in seen
                or type(status) is not str or status not in _ACTIONS
                or type(cap) is not str or cap not in ("memory.read", "file.inspect", "file.protect")
                or type(name) is not str or (cap == "memory.read" and name)
                or (cap != "memory.read" and not re.fullmatch("[a-z][a-z0-9]{0,11}", name))
                or (status == "done") != (result is not None)
                or (result is not None and (type(result) is not int or not 0 <= result < 2**63
                                            or cap == "file.inspect" and not 1 <= result <= 80
                                            or cap == "file.protect" and result != 1))):
            raise ValueError("invalid task row")
        seen.add(n)
        rows.append(dict(id=n, cap=cap, name=name, status=status, result=result))
    return rows


def _pixels(side, tasks, index, message):
    c = Canvas(side, _PAPER)
    c.rect(0, 0, 800, 90, _INK)
    c.text(34, 31, "PAOS", _MINT, 4)
    c.text(166, 35, "Tasks", _WHITE, 3)
    c.text(552, 37, "ESC  Serial console", _WHITE)
    c.rect(26, 112, 748, 304, _WHITE, 15)
    if not tasks:
        c.text(58, 196, "No tasks yet", _INK, 3)
        c.text(58, 254, "Create a task from the serial console.", _MUTED)
    else:
        selected = tasks[index]
        start = index // _PAGE * _PAGE
        for x, label in ((52, "ID"), (136, "Service"), (370, "Document"), (598, "State")):
            c.text(x, 136, label, _MUTED)
        for i, row in enumerate(tasks[start:start + _PAGE]):
            y = 180 + 40 * i
            ink = _INK
            if start + i == index:
                c.rect(38, y - 10, 724, 34, _TEAL, 7)
                ink = _WHITE
            c.text(52, y, str(row["id"]), ink)
            c.text(136, y, row["cap"], ink)
            c.text(370, y, row["name"] or "-", ink)
            c.text(598, y, row["status"].title(), ink)
        status = selected["status"]
        if selected["cap"] == "file.protect":
            # A receipt describes a past lock. Only file protected reports current locks.
            # 回执只说明曾经加锁。当前锁定状态以 file protected 为准。
            detail = {"draft": "Read-only lock   G Approve  X Revoke",
                      "approved": "Read-only lock   R Apply    X Revoke",
                      "done": "Read-only lock applied at execution",
                      "revoked": "Read-only lock request revoked",
                      "uncertain": "Lock unknown. Reboot and check."}[status]
            c.text(40, 478, "Revoking a task cannot remove a lock.", _ALERT)
            c.text(40, 500, "Operator only: file unprotect " + selected["name"], _INK)
        elif status == "done":
            unit = "bytes" if selected["name"] else "MiB"
            detail = f"Result  {selected['result']} {unit}"
        else:
            detail = {"draft": "G Approve    X Revoke", "approved": "R Run    X Revoke",
                      "revoked": "Permission revoked", "uncertain": "Unknown. Reboot and check task."}[status]
        c.text(40, 445, detail, _ALERT if status == "uncertain" else _INK, 3)
        c.text(40, 548, "Up / Down  Select task", _MUTED)
        c.text(626, 548, f"{index + 1} of {len(tasks)}", _MUTED)
    c.text(40, 524, message, _ALERT)
    return c.image


def _session(dispatch, keys, paint):
    keys.set_local(True)
    index = 0
    message = ""
    tasks = _tasks(dispatch)
    while True:
        paint(tasks, index, message)
        keys.arm()
        if not select.select([keys.fd], [], [], 120)[0]:
            return
        key = keys.read()
        if key == "esc":
            return
        if not tasks:
            continue
        if key in ("up", "left", "down", "right"):
            delta = -1 if key in ("up", "left") else 1
            index = min(len(tasks) - 1, max(0, index + delta))
            message = ""
            continue
        selected = tasks[index]
        action = _ACTIONS[selected["status"]].get(key)
        if action:
            # Bind the request to the visible ID, never to a refreshed list position.
            # 操作绑定屏幕上显示的编号，不能用刷新后的列表位置替代。
            n = selected["id"]
            reply = dispatch({"op": "task." + action, "id": n})
            message = "" if type(reply) is dict and reply.get("ok") is True else "Check task and receipt."
            tasks = _tasks(dispatch)
            index = next((i for i, item in enumerate(tasks) if item["id"] == n), 0)


def desktop(dispatch):
    """Return on Esc, inactivity or absent guest devices. / 退出、闲置或设备缺失时返回串口。"""
    if Path(__file__).resolve().parent != Path("/distribution/unified") or os.geteuid() != 1101:
        return False
    import fcntl
    import mmap
    from ..standalone.panel import Keyboard, kb, fb

    try:
        with closing(Keyboard()) as keys:
            bits = int.from_bytes(kb._get(keys.fd, 0x21, 96), "little")
            if not all(bits & (1 << code) for code in (1, 103, 108)):
                return False
            with open("/dev/fb0", "r+b", buffering=0, opener=fb._open_fb) as device:
                fd = device.fileno()
                layout = fb.geometry(fcntl.ioctl(fd, fb.GET_FIXED, bytes(80)),
                                     fcntl.ioctl(fd, fb.GET_VARIABLE, bytes(160)))
                side = 1200 if layout[0] >= 1200 and layout[1] >= 900 else 800
                with mmap.mmap(fd, layout[-1], flags=mmap.MAP_SHARED, prot=mmap.PROT_WRITE) as screen:
                    def paint(tasks, index, message):
                        fb.draw(screen, layout, _pixels(side, tasks, index, message), side)

                    try:
                        _session(dispatch, keys, paint)
                    finally:
                        fb.draw(screen, layout, Canvas(side, _INK).image, side)
    except (OSError, ValueError):
        return False
    return True
