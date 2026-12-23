"""Resident framebuffer and USB controls. / 常驻桌面与 USB 控制。"""
import fcntl
from functools import lru_cache
import json
import mmap
import os
from pathlib import Path
import re
import select
import subprocess
import sys
import zlib

from ..assistant import keyboard as kb
from ..fabric import panel as fb

ROOT = Path(__file__).resolve().parent
KEYS = {**{i + 1: str(i) for i in range(1, 9)}, 28: "enter",
        **{k: v for k, v in kb._KEYS.items() if v in "aynrwptq"}}
SIZES = (800, 1200)
STATUS = {
    "ready": "就绪   Ready", "allowed": "已授权   Granted", "revoked": "已撤销   Revoked",
    "denied": "未执行   Denied", "done": "完成   Done", "worker": "服务重启   Worker reset",
    "panel": "界面重启   Panel reset", "rotated": "已轮换   Rotated", "error": "异常   Error",
    "stopped": "已停止   Stopped", "pending": "等待   Pending",
}
VALUES = {**STATUS, "none": "暂无   No result", "desktop": "桌面端   Desktop",
          "edge": "边缘端   Edge", "equal": "相同   Equal", "off": "未授权   Off",
          "on": "已授权   On", "linked": "已连接   Connected", "offline": "未连接   Offline",
          "blocked": "已阻止   Blocked", "clear": "正常   Clear",
          "online-fixture": "隔离模拟   Online fixture"}
COUNT = ("generation", "boots", "completed", "remaining", "credit", "worker")
FLAGS = ("approval", "allowed", "blocked", "edge")
FIELDS = {*COUNT, *FLAGS, "page", "device", "latest", "route", "status"}
LABEL = {
    "edge": "边缘端   Edge", "generation": "身份代次   Generation",
    "boots": "启动次数   Boots", "allowed": "持续授权   Access",
    "remaining": "核心配额   Core runs left", "completed": "完成次数   Completed",
    "credit": "模拟余额   µUSD left", "worker": "服务进程   Worker PID",
    "latest": "上次结果   Last result", "route": "推理路径   Route",
    "blocked": "保护状态   Guard", "device": "本机标识   Device ID",
}
# Feature, supporting text and live fields. / 主题、说明与实时字段。
PAGES = (
    ("概览", "Home", "latest", "上次可用内存比较   Last memory comparison",
     "edge allowed remaining completed"),
    ("设备", "Devices", "device", "本机标识   Desktop ID",
     "generation edge boots latest"),
    ("助理", "Assistant", "latest", "哪台设备的可用内存最多？   Most free memory",
     "route edge allowed remaining"),
    ("服务", "Services", "worker", "服务进程 PID   启动评级 300 µUSD / start",
     "route edge blocked completed"),
    ("权限", "Permissions", "allowed", "持续授权   Repeated comparisons",
     "blocked generation remaining credit"),
    ("预算", "Budget", "remaining", "剩余核心配额   Core comparisons left",
     "credit completed allowed blocked"),
    ("历史", "History", "completed", "已完成比较   Completed comparisons",
     "latest boots generation remaining"),
    ("设置", "Settings", "generation", "本机身份代次   Local identity generation",
     "device worker boots allowed"),
)
DIGITS = "0123456789abcdef"
ATLAS = (*VALUES, *DIGITS)


def _check(s):
    if (type(s) is not dict or s.keys() != FIELDS
            or any(type(s[k]) is not int or not 0 <= s[k] < 10**16 for k in COUNT)
            or any(type(s[k]) is not bool for k in FLAGS)
            or type(s["page"]) is not int or not 1 <= s["page"] <= 8
            or type(s["device"]) is not str or not re.fullmatch("[0-9a-f]{16}", s["device"])
            or s["latest"] not in ("none", "desktop", "edge", "equal")
            or s["status"] not in STATUS or s["route"] != "online-fixture"):
        raise ValueError("bad public snapshot")


class Keyboard:
    """Controller only. Arm after the new frame is visible. / 绘制后再接收新输入。"""
    keys = KEYS

    def __init__(self):
        self.fd = kb._open_keyboard()
        self.armed = None

    def arm(self):
        self.armed = None
        self.armed = kb._arm(self.fd)

    def read(self, approval=False, timeout=None):
        armed, self.armed = self.armed, None
        if armed is None or type(approval) is not bool:
            raise PermissionError("keyboard not armed")
        if approval:
            timeout = min(30, timeout) if timeout is not None else 30
        deadline = armed + int(timeout * 1e6) if approval else None
        wait = max(0, deadline - kb._now()) / 1e6 if approval else timeout
        if not select.select([self.fd], [], [], wait)[0]:
            if approval:
                return "n"
            self.armed = armed
            return None
        limit = kb._now() + 5_000_000
        code = kb._stroke(self.fd, armed, min(deadline, limit) if deadline else limit)
        kb._neutral(self.fd)
        key = self.keys.get(code, "invalid")
        if approval:
            if key == "y" and not select.select([self.fd], [], [], 0)[0]:
                return "y"
            return "n"
        return "invalid" if key == "y" else key

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None


class Panel:
    frame_limit = 512
    """One in-flight display request. No controller handles in the child.
    单帧请求，子进程不继承控制端句柄。
    """
    module = "distribution.resident.panel"

    def __init__(self):
        self.process = None
        self.restart()

    @property
    def alive(self):
        return self.process is not None and self.process.poll() is None

    @property
    def pid(self):
        return self.process.pid

    def restart(self):
        self.close()
        # Cold interpreter and framebuffer startup precede the first ACK only.
        # 冷启动的解释器和帧缓冲初始化仅占用首帧等待时间。
        self.first_frame = True
        self.process = subprocess.Popen(
            ["/usr/bin/python3", "-EsBu", "-m", self.module],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            cwd="/", close_fds=True, bufsize=0)

    def snapshot(self, state):
        _check(state)
        return state

    def render(self, state):
        state = self.snapshot(state)
        data = json.dumps(state, separators=(",", ":")).encode("ascii") + b"\n"
        p = self.process
        try:
            if (not p or len(data) > self.frame_limit or p.stdin.write(data) != len(data)
                    or not select.select([p.stdout], [], [], 60 if self.first_frame else 15)[0] or p.stdout.read(1) != b"+"):
                raise OSError("frame not acknowledged")
            self.first_frame = False
        except OSError:
            self.close()
            raise

    def close(self):
        p, self.process = self.process, None
        if p:
            p.stdin.close()
            p.stdout.close()
            try:
                p.wait(timeout=1)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()


def _serve(paint=None, *, frame_limit=512):
    if paint is None:
        paint = pixels
    if ROOT != Path("/distribution/resident") or os.geteuid() != 1101:
        raise PermissionError("guest only")
    with open("/dev/fb0", "r+b", buffering=0, opener=fb._open_fb) as device:
        fd = device.fileno()
        layout = fb.geometry(fcntl.ioctl(fd, fb.GET_FIXED, bytes(80)),
                             fcntl.ioctl(fd, fb.GET_VARIABLE, bytes(160)))
        side = 1200 if layout[0] >= 1200 and layout[1] >= 900 else 800
        with mmap.mmap(fd, layout[-1], flags=mmap.MAP_SHARED, prot=mmap.PROT_WRITE) as screen:
            while line := sys.stdin.buffer.readline(frame_limit + 1):
                if len(line) > frame_limit or not line.endswith(b"\n"):
                    raise ValueError("bad frame")
                fb.draw(screen, layout, paint(json.loads(line), side), side)
                sys.stdout.buffer.write(b"+")
                sys.stdout.buffer.flush()


@lru_cache(maxsize=3)
def _read(name, side, size, root=None):
    with ((ROOT if root is None else root) / f"{name}-{side}.bgra.z").open("rb") as source:
        compressed = source.read(size + 1)
    decoder = zlib.decompressobj()
    data = decoder.decompress(compressed, size + 1)
    if len(data) != size or not decoder.eof or decoder.unused_data or len(compressed) > size:
        raise ValueError("bad asset")
    return data


def pixels(state, side):
    _check(state)
    if side not in SIZES:
        raise ValueError("invalid width")
    page = 0 if state["approval"] else state["page"]
    image = bytearray(_read(f"page{page}", side, 3 * side * side))
    scale = lambda n: n * side // 800
    marks = dict(state)
    for key, yes, no in (("allowed", "on", "off"), ("blocked", "blocked", "clear"),
                         ("edge", "linked", "offline")):
        marks[key] = yes if state[key] else no

    def place(key, x, y, big=False):
        width, height = scale(320 if big else 224), scale(44 if big else 32)
        size = width * height * 4
        atlas = _read("large" if big else "small", side, len(ATLAS) * size)
        value = str(marks[key])
        digit = key in COUNT or key == "device"
        step = scale(20 if big else 14) if digit else width
        for i, token in enumerate(value if digit else (value,)):
            pos = ATLAS.index(token) * size
            dest = (scale(y) * side + scale(x) + i * step) * 4
            for _ in range(height):
                image[dest:dest+4*step] = atlas[pos:pos+4*step]
                pos += width * 4
                dest += side * 4

    if page:
        _, _, feature, _, rows = PAGES[page - 1]
        place("status", 530, 30)
        place(feature, 232, 148, True)
        for i, key in enumerate(rows.split()):
            place(key, 528, 258 + 50 * i)
    else:
        place("remaining", 406, 362)
        place("credit", 406, 402)
    return image

def build(directory):
    """Only the builder needs Pillow. / 仅在构建时依赖 Pillow。"""
    from PIL import Image
    from ..assistant.assets import Art, AMBER, BLUE, INK, LINE, MUTED, NAVY, TEAL, TILE, coords

    def save(name, arts):
        for side in SIZES:
            chunks = []
            for art in arts:
                size = tuple(n * side // 1600 for n in art.image.size)
                image = art.image.resize(size, Image.Resampling.LANCZOS)
                chunks.append(image.tobytes("raw", "BGRA"))
            (directory / f"{name}-{side}.bgra.z").write_bytes(zlib.compress(b"".join(chunks)))

    for name, w, h, unit, size in (("small", 224, 32, 14, 16), ("large", 320, 44, 20, 24)):
        cells = []
        for token in ATLAS:
            cell = Art(w, h, TILE)
            tint = TEAL if token in ("on", "linked", "done", "allowed", "clear") else INK
            if token in ("denied", "error", "blocked", "off", "revoked", "offline"):
                tint = AMBER
            if token in DIGITS:
                cell.label(unit // 2, h // 2, size, token, tint, limit=unit, align="m")
            else:
                cell.label(0, h // 2, size, VALUES[token], tint, limit=w)
            cells.append(cell)
        save(name, cells)

    for number, (zh, en, feature, hint, rows) in enumerate(PAGES, 1):
        art = Art()
        box, text = art.box, art.label
        box(184, 24, 1, 552, LINE)
        box(26, 29, 32, 25, TEAL, 9)
        box(26, 41, 8, 24, TEAL)
        box(34, 36, 15, 10, NAVY, 4)
        box(49, 57, 9, 9, TEAL, 4)
        text(72, 47, 29, "PAOS")
        for i, (title, name, *_) in enumerate(PAGES, 1):
            y = 114 + 48*(i-1)
            active = i == number
            if active:
                box(12, y-20, 160, 40, TILE, 10)
                box(12, y-12, 3, 24, TEAL, 2)
            text(26, y, 14, str(i), TEAL if active else BLUE)
            text(46, y, 16, title, TEAL if active else INK)
            text(85, y, 14, name, TEAL if active else MUTED, limit=86)
        text(26, 520, 15, "隔离实验   Lab", BLUE)
        text(26, 559, 16, "Q   退出  Quit", MUTED)
        text(208, 45, 29, zh)
        text(282, 48, 22, en, MUTED)
        box(496, 24, 278, 44, TILE, 13)
        box(510, 42, 8, 8, BLUE, 4)
        box(208, 88, 566, 138, TILE, 17)
        text(232, 122, 16, hint, BLUE, limit=360)
        # Desktop, Edge and Micro linked in one domain. / 三节点协作图。
        for radius, color in ((59, NAVY), (44, LINE), (28, LINE)):
            art.pen.ellipse(coords(680-radius, 157-radius, 680+radius, 157+radius),
                            outline=color, width=3)
        for x, y, color in ((627, 131, BLUE), (712, 187, TEAL), (695, 99, AMBER)):
            box(x-5, y-5, 10, 10, color, 5)
        box(662, 145, 36, 23, TEAL, 4)
        box(665, 148, 30, 17, TILE, 2)
        box(671, 172, 18, 3, TEAL, 1)
        box(208, 244, 566, 212, TILE, 17)
        for i, key in enumerate(rows.split()):
            y = 274 + 50*i
            text(232, y, 16, LABEL[key], MUTED, limit=282)
            if i != 3:
                box(232, y+25, 516, 1, LINE)
        box(208, 478, 188, 46, TEAL, 11)
        text(302, 501, 16, "Enter   比较内存  Run", NAVY, align="m", limit=184)
        text(423, 501, 16, "A   授权  Allow", TEAL)
        text(612, 501, 16, "R   撤销  Revoke", AMBER)
        text(209, 558, 15, "W   重启服务  Worker", MUTED)
        text(416, 558, 15, "P   重启界面  Panel", MUTED)
        text(608, 558, 15, "T   轮换  Rotate", MUTED)
        save(f"page{number}", [art])

    art = Art()
    text, box = art.label, art.box
    text(42, 48, 17, "PAOS    /    持续授权   Standing permission", AMBER)
    text(42, 104, 30, "允许重复比较内存？   Allow repeated checks?", limit=720)
    for i, (zh, en) in enumerate((
        ("使用隔离的线上模型模拟服务，比较本机与已绑定 Edge 的可用内存。",
         "Use the isolated model fixture to compare this desktop and the pinned Edge."),
        ("向 Micro 发送状态并保存结果。每次模拟扣款 50 微美元，需余额至少 320。",
         "Notify Micro and save the result. Each run costs 50 simulated µUSD and needs 320."),
        ("重启后仍有效，直到按 R 撤销、轮换身份或用尽预算。",
         "Persists across boots until R revokes it, identity rotates or the budget runs out."))):
        text(44, 164+i*66, 18, zh, limit=712)
        text(44, 190+i*66, 16, en, MUTED, limit=712)
    box(42, 350, 716, 98, TILE, 14)
    text(64, 378, 16, LABEL["remaining"], MUTED)
    text(64, 418, 16, LABEL["credit"], MUTED)
    box(42, 480, 335, 62, TEAL, 14)
    text(210, 511, 20, "Y   持续授权   Allow", NAVY, align="m")
    text(424, 511, 18, "N   取消   Cancel")
    text(42, 569, 15, "30 秒内单独按 Y 确认    Press Y alone within 30 seconds", MUTED)
    save("page0", [art])


if __name__ == "__main__":
    if len(sys.argv) == 2:
        build(Path(sys.argv[1]))
    elif len(sys.argv) == 1:
        _serve()
    else:
        sys.exit(2)
