"""Standalone Full display and local USB input. / 独立 Full 桌面与本地 USB 输入。"""
import fcntl
import mmap
import os
from pathlib import Path
import select
import sys
import zlib

from ..assistant import keyboard as kb
from ..fabric import panel as fb

ROOT = Path(__file__).resolve().parent
SIDES = (800, 1200)
KEYS = {2: "1", 3: "2", 16: "q", 28: "enter"}
_DASHBOARD = {**KEYS, 59: "f1", 60: "f2", 61: "f3", 62: "f4", 63: "f5", 66: "f8", 67: "f9"}
_LOCAL = {**_DASHBOARD, **kb._KEYS, **dict(enumerate("1234567890", 2)),
          1: "esc", 14: "backspace", 15: "tab", 57: "space", 64: "f6", 65: "f7",
          103: "up", 105: "left", 106: "right", 108: "down"}
STATUS = {"ready": "就绪   Ready", "done": "已读取   Measured", "denied": "未执行   Denied",
          "error": "错误   Error", "stopped": "正在关机   Powering off"}
NUMBERS = ("total", "available", "cpus", "tasks")
NOTICES = ("classified", "uncertain")
LOCAL_COUNTS = {"files": 16, "apps": 5, "cpus": 1536}
FIELDS = {*NUMBERS, "page", "core", "keyboard", "status"}
DIGITS = "0123456789"
# Logical size and ordered cells of each strip. / 各组图块的逻辑尺寸与顺序。
TILES = {
    "large": (28, 64, DIGITS), "small": (16, 36, DIGITS),
    "status": (218, 36, tuple(STATUS)), "core": (196, 36, (False, True)),
    "controls": (736, 60, (False, True)),
    "disk": (352, 50, (True,)),
}


def _check(s):
    if (type(s) is not dict or s.keys() not in (FIELDS, FIELDS | {"notice"}, FIELDS | {"local_disk"}, FIELDS | {"local_disk", "shared"},
                                                     FIELDS | {"local_disk", "shared", "notice"})
            or ("notice" in s and (type(s["notice"]) is not str or s["notice"] not in NOTICES))
            or ("shared" in s and s["shared"] is not True)
            or ("local_disk" in s and s["local_disk"] is not True)
            or type(s["page"]) is not int or s["page"] not in (1, 2)
            or any(type(s[k]) is not int or not 0 <= s[k] < 10**10 for k in NUMBERS)
            or not s["total"] or not s["cpus"] or s["available"] > s["total"]
            or type(s["core"]) is not bool or type(s["keyboard"]) is not bool
            or type(s["status"]) is not str or s["status"] not in STATUS):
        raise ValueError("invalid standalone snapshot")


class Keyboard:
    """Arm only after painting. Unknown keys have no action. / 绘制后才接收新按键。"""
    def __init__(self):
        self._keys = KEYS
        self.fd = kb._open_keyboard()
        self.armed = None
        try:
            bits = int.from_bytes(kb._get(self.fd, 0x21, 96), "little")
            if not all(bits & (1 << code) for code in KEYS):
                raise PermissionError("incomplete USB keyboard")
        except BaseException:
            self.close()
            raise

    def set_local(self, active):
        """Opt in before painting. Never carry input across frames. / 绘制前启用，不跨帧沿用输入。"""
        self.armed = None
        if type(active) is not bool:
            raise PermissionError("invalid keyboard focus")
        self._keys = _LOCAL if active else _DASHBOARD

    def arm(self):
        self.armed = None
        self.armed = kb._arm(self.fd)

    def read(self):
        armed, self.armed = self.armed, None
        if armed is None:
            raise PermissionError("keyboard not armed")
        select.select([self.fd], [], [])
        code = kb._stroke(self.fd, armed, kb._now() + 5_000_000)
        kb._neutral(self.fd)
        return self._keys.get(code, "invalid")

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None


def _asset(name, side, expected):
    with (ROOT / f"{name}-{side}.bgra.z").open("rb") as stream:
        data = stream.read(expected + 1)
    decoder = zlib.decompressobj()
    raw = decoder.decompress(data, expected + 1)
    if len(data) > expected or len(raw) != expected or not decoder.eof or decoder.unused_data:
        raise ValueError("invalid display asset")
    return raw


_METER_GENERATIONS = {
    "absent": (0,), "installed": (1,), "granted": (2,), "uncertain": (3,),
    "done": (4,), "revoked": (3, 5), "removed": (2, 3, 4, 5, 6),
}


def _check_meter(data):
    if (type(data) is not dict or any(type(k) is not str for k in data)
            or data.keys() != {"status", "generation", "result", "denied"}):
        raise ValueError("invalid meter fields")
    status, generation, result = data["status"], data["generation"], data["result"]
    if (type(status) is not str or status not in _METER_GENERATIONS
            or type(generation) is not int or generation not in _METER_GENERATIONS[status]
            or type(data["denied"]) is not bool
            or (result is not None) != (status == "done" or generation >= 5)
            or (result is not None and (type(result) is not int or not 0 <= result <= 1536))):
        raise ValueError("invalid meter state")


def _check_ai(data, *, asynchronous=False, local=None):
    if type(data) is not dict or data.keys() != {"status", "denied", "result", "input_tokens", "output_tokens"}:
        raise ValueError("invalid document task fields")
    status, result = data["status"], data["result"]
    used, generated = data["input_tokens"], data["output_tokens"]
    states = ("absent", "approved", "queued", "uncertain", "classified", "executing", "done", "revoked")
    if asynchronous:
        states += ("pending",)
    if (type(status) is not str or status not in states
            or type(data["denied"]) is not bool
            or (result is not None) != (status == "done")
            or (result is not None and (type(result) is not int or not 0 <= result <= 1536))
            or type(used) is not int or type(generated) is not int):
        raise ValueError("invalid document task")
    if local:
        if (status not in ("absent", "approved", "executing", "done", "revoked") or used or generated
                or (result is not None and not 1 <= result <= LOCAL_COUNTS[local])):
            raise ValueError("invalid local count")
        return
    if used or generated:
        if status not in ("classified", "executing", "done", "revoked") or not (
                1 <= used <= 4096 and 1 <= generated <= 32):
            raise ValueError("invalid usage")
    elif status in ("classified", "executing", "done"):
        raise ValueError("missing usage")


def _history(data, receipt):
    # Saved task paths remain displayable after source removal.
    # 原文件删除后任务路径仍可显示。
    from ..unified import documents

    if (type(data) is not dict or data.keys() != {"id", "count", "folder", "name"}
            or type(data["count"]) is not int or type(data["id"]) is not int
            or not 0 <= data["id"] <= data["count"] <= 128
            or (data["id"] == 0) != (receipt["status"] == "absent")
            or type(data["folder"]) is not str or data["folder"] not in ("root", "work")
            or not documents._valid(data["name"])):
        raise ValueError("invalid task history")


def _workspace(state, side, desk):
    # Legacy standalone images omit these modules. / 旧版独立镜像不含这些模块。
    from ..unified import catalog, documents, notes, workspace

    if (not state["keyboard"] or type(desk) is not dict or type(desk.get("app")) is not str
            or desk["app"] not in ("home", *workspace.APPS)):
        raise ValueError("invalid standalone application")
    app = desk["app"]
    fields = {"app", "notes", "offset"}
    if "local_disk" in state:
        if desk.get("local_disk") is not True:
            raise ValueError("inconsistent disk state")
        fields.add("local_disk")
    ram = desk.get("home_ram") is True and "local_disk" not in state
    events = desk.get("events") is True and (state.get("shared") is True or ram)
    if ram and events:
        fields.add("home_ram")
    if events:
        fields.add("events")
        if type(desk.get("notice")) is str and desk["notice"] in NOTICES:
            fields.add("notice")
    if app in ("documents", "apps"):
        fields.add(app)
    if app == "apps" and "meter" in desk and ("local_disk" not in state or state.get("shared") is True):
        fields.add("meter")
    home = events and desk.get("resident") is True and desk.get("home") is True
    if app == "documents" and (state.get("shared") is True or ram):
        if home:
            fields.add("home")
            if "ai" not in desk:
                if (desk.get("asynchronous") is not True or type(desk.get("task_count")) is not int
                        or not 0 <= desk["task_count"] <= 128):
                    raise ValueError("invalid task count")
                fields.add("task_count")
        if desk.get("resident") is True:
            fields.add("resident")
            if "ai" in desk:
                action = desk.get("action")
                if type(action) is str and (action in ("available", "total", "used")
                                            or (events and action in LOCAL_COUNTS)):
                    fields.add("action")
            elif desk.get("asynchronous") is True:
                fields.add("asynchronous")
        if "ai" in desk:
            fields.add("ai")
            if events and "action" not in fields:
                raise ValueError("missing event action")
            local = action if "action" in fields and action in LOCAL_COUNTS else None
            _check_ai(desk["ai"], asynchronous="action" in fields, local=local)
            if home:
                _history(desk.get("history"), desk["ai"])
                fields.add("history")
            elif "notice" in desk and (local or desk["notice"] != desk["ai"]["status"]):
                raise ValueError("inconsistent notification")
        elif desk.get("ai_ready") is True:
            fields.add("ai_ready")
            if desk.get("ai_locked") is True:
                fields.add("ai_locked")
    if desk.keys() != fields or type(desk["offset"]) is not int or desk["offset"] != 0:
        raise ValueError("invalid standalone workspace")
    notes.validate(desk["notes"])
    if app != "notes" and desk["notes"] != notes.Notes().snapshot():
        raise ValueError("hidden notes")
    if app == "documents":
        doc = desk["documents"]
        documents.validate(doc)
        if home:
            if (("ai" in desk or "ai_ready" in desk) and doc["mode"] != "list"
                    or "ai_ready" in desk and not doc["names"]):
                raise ValueError("invalid task selection")
        elif ("ai" in desk or "ai_ready" in desk) and (
                doc["mode"] != "list" or "folder" in doc or not doc["names"]
                or doc["names"][doc["index"]] != "demo"):
            raise ValueError("invalid sample selection")
        if "local_disk" not in state and not ram and ("folder" in doc or doc["mode"] in ("stats", "stats_error")):
            raise ValueError("local disk required")
    elif app == "apps":
        catalog.validate(desk["apps"])
        if "meter" in desk:
            if desk["apps"]["confirm"]:
                raise ValueError("hidden uninstall confirmation")
            _check_meter(desk["meter"])
    return workspace.render(side, desk, dict(state, ram_only="local_disk" not in state), [])


def pixels(state, side, *, desk=None):
    """Compose one 4:3 BGRA frame without Pillow. / 来宾只用标准库合成画面。"""
    _check(state)
    if type(side) is not int or side not in SIDES:
        raise ValueError("unsupported display width")

    if desk is not None:
        return _workspace(state, side, desk)

    def scale(n):
        return n * side // 800

    image = bytearray(_asset(f"page{state['page']}", side, 3 * side * side))
    strips = {}

    def put(name, x, y, token):
        w, h, entries = TILES[name]
        width, height = scale(w), scale(h)
        size = width * height * 4
        if name not in strips:
            strips[name] = _asset(name, side, size * len(entries))
        src = entries.index(token) * size
        dst = (scale(y) * side + scale(x)) * 4
        for _ in range(height):
            image[dst:dst+4*width] = strips[name][src:src+4*width]
            src += width * 4
            dst += side * 4

    def number(key, x, y, size="small"):
        for n, digit in enumerate(str(state[key])):
            put(size, x + n*TILES[size][0], y, digit)

    put("status", 542, 90, state["status"])
    if "local_disk" in state or "notice" in state:
        if "notice" in state:
            # Use the disk strip, preserving dashboard controls and readings.
            # 临时使用磁盘提示区，保留仪表盘按键和读数。
            from ..unified import workspace
            c = workspace.Canvas(side, workspace.PAPER)
            c.image = image
            ready = state["notice"] == "classified"
            c.rect(172, 84, 352, 50, workspace.TEAL if ready else workspace.ALERT, 8)
            c.text(184, 102, "F8  Review task" if ready else "F8  Outcome unknown", workspace.WHITE)
        else:
            put("disk", 172, 84, True)
    put("controls", 32, 516, state["keyboard"])
    if state["page"] == 1:
        number("available", 56, 192, "large")
        number("total", 438, 192, "large")
        # Available share, rounded down to whole pixels. / 可用内存占比向下取整到像素。
        span = scale(688) * state["available"] // state["total"]
        fill = b"\xc5\xe1\x57\xff" * span
        for row in range(scale(288), scale(300)):
            dst = (side * row + scale(56)) * 4
            image[dst:dst+4*span] = fill
        number("tasks", 52, 416)
        put("core", 306, 416, state["core"])
        number("cpus", 550, 416)
    else:
        number("cpus", 234, 224, "large")
        number("total", 548, 340)
        number("available", 548, 388)
        number("tasks", 548, 436)
        put("core", 548, 240, state["core"])
    return image


def show(state, *, desk=None):
    if ROOT != Path("/distribution/standalone") or os.geteuid() != 1101:
        raise PermissionError("standalone guest required")
    with open("/dev/fb0", "r+b", buffering=0, opener=fb._open_fb) as device:
        fd = device.fileno()
        layout = fb.geometry(fcntl.ioctl(fd, fb.GET_FIXED, bytes(80)),
                             fcntl.ioctl(fd, fb.GET_VARIABLE, bytes(160)))
        side = 1200 if layout[0] >= 1200 and layout[1] >= 900 else 800
        data = pixels(state, side, desk=desk)
        with mmap.mmap(fd, layout[-1], flags=mmap.MAP_SHARED, prot=mmap.PROT_WRITE) as screen:
            fb.draw(screen, layout, data, side)


def build(directory):
    """Render the fixed text and numeric glyphs on the builder. / 构建端生成固定文字与数字。"""
    from PIL import Image
    from ..assistant.assets import Art, AMBER, BLUE, INK, LINE, MUTED, NAVY, TEAL, TILE

    def save(name, arts):
        for side in SIDES:
            chunks = []
            for art in arts:
                dims = tuple(n * side // 1600 for n in art.image.size)
                resized = art.image.resize(dims, Image.Resampling.LANCZOS)
                chunks.append(resized.tobytes("raw", "BGRA"))
            (directory / f"{name}-{side}.bgra.z").write_bytes(zlib.compress(b"".join(chunks)))

    for name, (width, height, entries) in TILES.items():
        cells = []
        for token in entries:
            tile = Art(width, height, NAVY if name in ("controls", "disk") else TILE)
            text, box = tile.label, tile.box
            if name in ("large", "small"):
                size = 44 if name == "large" else 23
                text(width // 2, height // 2, size, token, align="m", limit=width)
            elif name == "status":
                accent = AMBER if token in ("denied", "error") else TEAL
                box(6, 14, 8, 8, accent, 4)
                text(25, 18, 16, STATUS[token], accent, limit=190)
            elif name == "core":
                text(0, 18, 19, "运行中   Active" if token else "不可用   Offline",
                     TEAL if token else AMBER, limit=190)
            elif name == "disk":
                text(8, 13, 15, "F1 桌面   F8 文档存本地盘，其他仅内存", TEAL, limit=340)
                text(8, 36, 14, "F1 Home   F8 Docs on disk   Others in RAM", MUTED, limit=340)
            elif token:
                box(0, 3, 258, 54, TEAL, 12)
                box(12, 12, 61, 36, NAVY, 7)
                text(42, 30, 16, "Enter", TEAL, align="m")
                text(88, 30, 16, "读取内存   Measure", NAVY, limit=163)
                text(288, 30, 15, "USB 键盘已连接   Keyboard ready", MUTED, limit=246)
                text(734, 30, 16, "Q   关机   Power off", AMBER, align="r", limit=184)
            else:
                box(0, 3, 736, 54, TILE, 12)
                text(20, 30, 16, "只读   Read only", AMBER)
                text(710, 30, 16, "未检测到可用 USB 键盘   No usable USB keyboard",
                     MUTED, align="r", limit=505)
            cells.append(tile)
        save(name, cells)

    for page in (1, 2):
        art = Art()
        box, text = art.box, art.label
        box(32, 24, 35, 27, TEAL, 10)
        box(32, 35, 9, 28, TEAL)
        box(41, 32, 17, 11, NAVY, 5)
        box(55, 55, 9, 9, TEAL, 4)
        text(82, 44, 31, "PAOS")
        box(184, 30, 1, 27, LINE)
        text(204, 45, 20, "PC Live", MUTED)
        for i, label in enumerate(("概览   Overview", "硬件   Hardware"), 1):
            x = 404 + 184 * (i-1)
            active = i == page
            if active:
                box(x, 22, 180, 44, TILE, 10)
            text(x+14, 44, 16, str(i), TEAL if active else BLUE)
            text(x+37, 44, 16, label, TEAL if active else MUTED, limit=142)
        text(32, 108, 16, "离线   Offline", BLUE)
        box(158, 98, 1, 20, LINE)
        text(180, 108, 16, "仅在内存中运行   RAM only", MUTED)
        box(532, 90, 236, 36, TILE, 10)
        if page == 1:
            box(32, 146, 736, 190, TILE, 18)
            text(58, 176, 17, "可用内存   Available   /   MiB", TEAL)
            text(440, 176, 17, "内存总量   Total   /   MiB", MUTED)
            box(398, 170, 1, 80, LINE)
            box(56, 288, 688, 12, LINE)
            text(56, 318, 13, "可用内存占比   Available share", MUTED)
            for x, name in ((32, "完成任务   Tasks"), (282, "本机 Rust Core   Local"),
                            (532, "逻辑 CPU   CPUs")):
                box(x, 356, 236, 126, TILE, 15)
                text(x+22, 389, 16, name, BLUE, limit=196)
        else:
            box(32, 146, 736, 160, TILE, 18)
            # A stylized chip, separate from the measured logical CPU count.
            # 芯片图标与实测逻辑处理器数分开呈现。
            for offset in range(6):
                box(88+offset*14, 166, 4, 120, LINE, 2)
                box(65, 188+offset*14, 120, 4, LINE, 2)
            box(76, 177, 98, 98, TEAL, 13)
            box(80, 181, 90, 90, TILE, 10)
            box(92, 193, 66, 66, LINE, 8)
            text(125, 226, 19, "CPU", TEAL, align="m")
            text(236, 180, 19, "x86_64    /    UEFI")
            text(236, 211, 16, "逻辑处理器   Logical CPUs", BLUE)
            box(522, 174, 1, 104, LINE)
            text(548, 205, 17, "本机 Rust Core", BLUE)
            box(32, 326, 736, 162, TILE, 18)
            for n, label in enumerate(("内存总量   Total memory   /   MiB",
                                       "可用内存   Available memory   /   MiB",
                                       "完成任务   Completed tasks")):
                y = 358 + 48*n
                text(58, y, 17, label, MUTED)
                if n < 2:
                    box(56, y+24, 688, 1, LINE)
        save(f"page{page}", [art])


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(2)
    build(Path(sys.argv[1]))
