"""Independent local console. No role or command supplied by the host.
独立本机控制台。无需宿主指定角色或下发任务。
"""
from contextlib import closing, ExitStack
import os
from pathlib import Path
import re
import select
import sys
import time

from ..assistant.core import Client, CoreError

ROOT = Path("/state/session")
SERVICE = "memory"
LIMIT = 512


def memory(path=Path("/proc/meminfo")):
    fields = {}
    with path.open("rb") as stream:
        data = stream.read(65537)
    if len(data) > 65536:
        raise ValueError("meminfo size")
    for line in data.splitlines():
        if line.startswith((b"MemTotal:", b"MemAvailable:")):
            match = re.fullmatch(rb"(MemTotal|MemAvailable): +([0-9]{1,13}) kB", line)
            if not match or match[1] in fields:
                raise ValueError("meminfo format")
            fields[match[1]] = int(match[2])
    if (len(fields) != 2 or not 0 <= fields[b"MemAvailable"] <= fields[b"MemTotal"]
            or fields[b"MemTotal"] < 1024):
        raise ValueError("meminfo values")
    return fields[b"MemTotal"] // 1024, fields[b"MemAvailable"] // 1024


def require(condition):
    if not condition:
        raise CoreError("standalone protocol")


def write(api, operation, **fields):
    response = api.call(operation, **fields)
    require(type(response) is dict and not response)


def start_memory(api):
    write(api, "enroll", id="desktop", kind="device")
    write(api, "register", id=SERVICE, device="desktop", capability="memory.read")
    write(api, "start_service", id=SERVICE)


def measure_once(api, actor, task, grant, *, view=None):
    """Sample only after Core admission. Return the selected value after settlement.
    仅在核心准入后采样，核对结算后返回指定读数。
    """
    require(view is None or type(view) is str and view in ("total_mib", "available_mib"))
    write(api, "grant", id=grant, actor=actor, service=SERVICE, task=task)
    write(api, "submit", id=task, actor=actor, priority=1,
          steps=[dict(service=SERVICE, grant=grant)])
    claim = api.call("claim", id=task)
    require(type(claim) is dict and claim == {"index": 0, "service": SERVICE}
            and type(claim["index"]) is int)
    write(api, "check", id=task, index=0)
    total, available = memory()
    require(type(total) is int and type(available) is int
            and 0 <= available <= total < 10**10 and total > 0)
    if view is None:
        value = total, available
        result = f"mib.{total}.{available}"
    else:
        value = total if view == "total_mib" else available
        result = f"{view}.{value}"
    write(api, "finish", id=task, index=0, result=result)
    receipt = api.call("inspect", id=task, receipts=True)
    expected = dict(state="DONE", next=1, result=result,
                    steps=[dict(index=0, service=SERVICE, result=result)])
    require(type(receipt) is dict and receipt == expected
            and type(receipt["next"]) is int and type(receipt["steps"][0]["index"]) is int)
    return value


class Session:
    """Enter and approved document tasks share the same Core session.
    本机回车和已授权的文档任务共用同一核心会话。
    """

    def __init__(self, api):
        self.api = api
        self.count = 0
        self.pending = False
        write(api, "enroll", id="operator", kind="user")
        start_memory(api)

    def measure(self):
        require(not self.pending and self.count < LIMIT)
        self.pending = True
        number = self.count + 1
        task, grant = f"sample.{number}", f"allow.{number}"
        total, available = measure_once(self.api, "operator", task, grant)
        self.count = number
        self.pending = False
        return total, available


def _reading(session, action):
    # The model cannot supply a command. Select one local projection before admission.
    # 模型不能提供命令。准入前仅选择一种本地读数。
    require(action in ("available", "total", "used"))
    total, available = session.measure()
    return {"total": total, "available": available, "used": total - available}[action]


def _task_reading(session, pages, desk, action):
    """Keep local counts off the classifier channel. / 本地计数不进入分类通道。"""
    if action == "files":
        snapshot = pages._verified()
        return len(snapshot["root"]) + len(snapshot["work"])
    if action == "apps":
        states = desk.catalog.snapshot()["states"]
        return sum(state != "absent" for state in states)
    if action == "cpus":
        return os.cpu_count()
    return _reading(session, action)


def event(*parts):
    print("STANDALONE", *parts, flush=True)


def _workspace(files=None, meter=None, intelligence=None):
    # Only unified Full ships the desk. Shared mode provides both adapters.
    # 仅统一 Full 包含桌面，共享模式同时提供两个适配器。
    if Path("/standalone-init").is_file():
        from ..unified.desk import Desk
        desk = Desk(files=files, meter=meter, intelligence=intelligence)
        desk.local_disk = files is not None
        desk.shared = files is not None and meter is not None
        return desk
    require(files is None and meter is None and intelligence is None)
    return None


def console(session, show, keys, desk=None):
    total, available = memory()
    cpus = os.cpu_count()
    require(type(cpus) is int and cpus > 0)
    state = dict(page=1, total=total, available=available, cpus=cpus, tasks=0,
                 core=True, keyboard=keys is not None, status="ready")

    if getattr(desk, "local_disk", False) is True:
        state["local_disk"] = True
    if getattr(desk, "shared", False) is True:
        state["shared"] = True

    def idle():
        if state["keyboard"]:
            state.update(keyboard=False)
            show(state.copy())
            event("INPUT_DOWN")
        while True:
            time.sleep(60)

    source = getattr(desk, "_intelligence", None)
    if getattr(source, "events", False) is not True:
        source = None

    def display(*message, notice=None):
        if desk is not None and keys is not None:
            try:
                keys.set_local(desk.active)
            except (OSError, ValueError):
                idle()
        if desk is not None and desk.active:
            view = desk.snapshot([])
            if state.get("local_disk"):
                view["local_disk"] = True
            if view["app"] != "notes":
                view["notes"] = dict(slot=1, text="", cursor=0, counts=[0, 0, 0])
            show(state.copy(), desk=view)
            message = ("DESK", view["app"])
        else:
            dashboard = state.copy()
            if source is not None and desk.notice is not None:
                dashboard["notice"] = desk.notice
            show(dashboard)
        if keys is not None:
            try:
                # Rearm after the notification frame to discard old confirmations.
                # 通知帧绘制后才重新接收按键，丢弃此前的确认。
                while True:
                    try:
                        keys.arm()
                        break
                    except PermissionError:
                        # Autorepeat is not release. Sleep until the next keyboard
                        # event and drain again until all keys are neutral.
                        # 自动重复不是释放。等待下一次键盘事件，再清空至无按键状态。
                        if notice is None:
                            raise
                        select.select([keys.fd], [], [])
            except (OSError, ValueError):
                idle()
        if notice is not None:
            event("NOTICE", notice)
        if desk is not None and desk.active:
            for field in ("meter", "ai"):
                if field in view:
                    import json
                    if field == "ai" and getattr(source, "home", False) is True:
                        # Keep filenames and document text off the serial channel.
                        # 串口仅报告编号和数量，不传文件名或正文。
                        history = source.history()
                        print("PAOS_HISTORY", json.dumps(dict(id=history["id"], count=history["count"]),
                                                         sort_keys=True), flush=True)
                    print("PAOS_" + field.upper(), json.dumps(view[field], sort_keys=True), flush=True)
        event(*message)

    display("READY", total, available, cpus, int(keys is not None))
    if keys is None:
        # Stay visible. There is no implicit command on missing input.
        # 缺少输入时只读显示，不自动产生操作。
        idle()
    while True:
        if source is not None and source.pending:
            # A simultaneously ready key belongs to the old frame. In particular
            # an R must not run a result the user has not seen yet.
            # 同时就绪的按键属于旧画面，禁止用它执行尚未展示的分类结果。
            ready = select.select([keys.fd, source.fileno()], [], [])[0]
            if keys.fd not in ready:
                notice = source.collect()
                if notice is not None:
                    desk.notify(notice)
                    display("DESK", "closed", notice=notice)
                continue
        try:
            key = keys.read()
        except PermissionError:
            key = "invalid"
        except (OSError, ValueError):
            idle()
        # While focused, even Enter and Q belong exclusively to the desktop.
        # 应用聚焦时，回车和 Q 也只能交给桌面处理。
        if desk is not None and (desk.active or key in ("f1", "f2", "f3", "f4", "f5", "f8", "f9")):
            require(desk.handle(key))
            state["tasks"] = session.count
            display("DESK", "closed")
            continue
        if key == "q":
            show(dict(state, status="stopped"))
            return
        if key in ("1", "2"):
            state.update(page=int(key), status="ready" if state["core"] else "error")
            display("PAGE", state["page"])
        elif key == "enter" and state["core"] and session.count < LIMIT:
            try:
                total, available = session.measure()
            except (CoreError, ValueError, OSError, KeyError, TypeError):
                state.update(core=False, status="error")
                display("ERROR")
            else:
                state.update(total=total, available=available, tasks=session.count, status="done")
                display("DONE", session.count, available)
        else:
            state.update(status="denied")
            display("DENIED")


def run():
    from .panel import Keyboard, show
    require(os.geteuid() == 1101 and os.environ.get("PAOS_KEYBOARD") in ("0", "1"))
    # The local domain is unique to this RAM session. It never enrolls a peer.
    # 会话域仅在本次内存启动中有效，不登记对端。
    requested_stop = False
    try:
        with ExitStack() as stack:
            files = meter = None
            modes = ("PAOS_HOME", "PAOS_LOCAL_DISK", "PAOS_METER", "PAOS_SHARED", "PAOS_AI")
            require(sum(name in os.environ for name in modes) <= 1)
            require("PAOS_SHARED_CUT" not in os.environ or "PAOS_SHARED" in os.environ)
            ai = "PAOS_AI" in os.environ
            volatile = (not any(name in os.environ for name in modes)
                        and Path("/standalone-init").is_file() and os.environ["PAOS_KEYBOARD"] == "1")
            if volatile or "PAOS_HOME" in os.environ:
                from ..unified.meter_guest import open_shared
                files, meter = stack.enter_context(open_shared(intelligence=True, volatile=volatile))
            elif ai or "PAOS_SHARED" in os.environ:
                from ..unified.meter_guest import open_shared
                files, meter = stack.enter_context(open_shared(intelligence=ai))
            elif "PAOS_LOCAL_DISK" in os.environ:
                from .disk import volume
                files = stack.enter_context(volume())
            elif "PAOS_METER" in os.environ:
                from ..unified.meter_guest import open_meter
                meter = stack.enter_context(open_meter())
            api = stack.enter_context(Client(ROOT / "core.db", os.urandom(32).hex()))
            session = Session(api)
            keys = None
            if os.environ["PAOS_KEYBOARD"] == "1":
                try:
                    keys = Keyboard()
                except OSError:
                    pass
            require(volatile or meter is None or keys is not None)
            if volatile and keys is None:
                files = meter = None
            if keys is None:
                console(session, show, None, desk=_workspace(files) if files is not None else None)
            else:
                with closing(keys):
                    intelligence = None
                    if getattr(files, "home", False) is True:
                        from ..unified import task_queue
                        process = None
                        if ai:
                            from ..unified import event_process
                            require(os.environ["PAOS_AI"] == "290")
                            process = event_process.Process()
                        intelligence = stack.enter_context(task_queue.Service(
                            files._pages, lambda action: _task_reading(session, files._pages, desk, action),
                            process))
                    elif ai:
                        if os.environ["PAOS_AI"] == "290":
                            from ..unified import event_process, event_task

                            def read_local(action):
                                return _task_reading(session, files._pages, desk, action)

                            intelligence = stack.enter_context(event_task.Service(
                                files._pages, read_local, event_process.Process()))
                        elif os.environ["PAOS_AI"] == "280":
                            from ..unified import async_task, query_process
                            intelligence = stack.enter_context(async_task.Service(
                                files._pages, lambda action: _reading(session, action),
                                query_process.Process()))
                        elif os.environ["PAOS_AI"] == "270":
                            from ..unified import resident_query, resident_task
                            intelligence = stack.enter_context(resident_task.Service(
                                files._pages, lambda: session.measure()[1], resident_query.query))
                        else:
                            require(os.environ["PAOS_AI"] == "1")
                            from ..unified.doc_task import Service
                            intelligence = Service(files._pages, lambda: session.measure()[1])
                    desk = _workspace(files, meter, intelligence)
                    if volatile:
                        desk.home_ram = True
                        desk.local_disk = desk.shared = False
                    console(session, show, keys, desk=desk)
            requested_stop = True
    except (CoreError, OSError):
        if not requested_stop:
            raise
        # A failed Core shutdown cannot cancel an explicit operator poweroff.
        # 核心清理异常须留痕，但不能取消操作者明确要求的关机。
        event("CORE_EXIT_ERROR")
    event("STOP")


if __name__ == "__main__":
    try:
        run()
    except Exception as exc:
        event("FAIL", type(exc).__name__)
        sys.exit(1)
