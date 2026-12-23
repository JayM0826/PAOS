"""Full report viewer. It cannot request measurements or issue grants.
Full 报告视图。此模块不发起采样或授权。
"""
from pathlib import Path
import sys
import zlib

from ..resident import panel as base
from . import catalog, documents, insights, notes, workspace
from .desk_keys import Keyboard

ROOT = Path(__file__).resolve().parent
PUBLIC = {"number", "winner", "desktop_mib", "edge_mib", "desktop_low", "edge_low"}
PRIVATE = {"notification", "summary_en", "summary_zh"}
WINNERS = {"desktop": "桌面端   Desktop", "edge": "边缘端   Edge", "equal": "相同   Equal"}
CELLS = {
    "consent": (736, 216, (0,)),
    "link": (166, 36, (0,)), "nav": (166, 426, (0,)),
    "title": (262, 66, (0,)), "body": (578, 380, ("empty", "saved", "unavailable")),
    "winner": (242, 44, tuple(WINNERS)), "memory": (28, 62, "0123456789"),
    "number": (16, 34, "0123456789"), "alert": (226, 38, (False, True)),
    "access": (216, 34, (False, True)),
}


def _validate(state):
    if type(state) is dict and "desk" in state:
        original = state.copy()
        app = original.pop("desk")
        rows = original.pop("rows", None)
        fields = {"app", "notes", "offset"}
        if (type(app) is not dict or type(app.get("app")) is not str
                or app["app"] not in ("home", *workspace.APPS)):
            raise ValueError("bad application")
        if app["app"] in ("documents", "apps"):
            fields.add(app["app"])
        if app["app"] == "notes" and "storage" in app:
            fields.add("storage")
        if (app.keys() != fields
                or type(rows) is not list or type(app["offset"]) is not int
                or not 0 <= app["offset"] < max(1, len(rows))
                or original.get("approval") is not False or original.get("report") is not None
                or original.get("page") != 1 or original.get("status") == "pending"):
            raise ValueError("bad local desktop")
        notes.validate(app["notes"])
        if app["app"] == "documents":
            doc = app["documents"]
            documents.validate(doc)
            if "folder" in doc or doc["mode"] in ("stats", "stats_error"):
                raise ValueError("local disk required")
        elif app["app"] == "apps":
            catalog.validate(app["apps"])
        storage = app.get("storage")
        if "storage" in app and (type(storage) is not str or storage not in workspace.STORAGE):
            raise ValueError("bad notes storage")
        hidden = app["app"] != "notes" or storage in ("disabled", "error")
        if hidden and app["notes"] != notes.Notes().snapshot():
            raise ValueError("hidden notes")
        insights.validate(rows)
        checked = _validate(original)
        if (len(rows) != min(8, checked["completed"])
                or rows and (rows[-1]["number"] != checked["completed"]
                             or rows[-1]["winner"] != checked["latest"])
                or not rows and checked["latest"] != "none"):
            raise ValueError("stale report window")
        return checked
    if type(state) is not dict or state.keys() != base.FIELDS | {"report"}:
        raise ValueError("unexpected snapshot")
    original = state.copy()
    report = original.pop("report")
    if type(state["page"]) is int and state["page"] == 9:
        original["page"] = 1
    base._check(original)
    if state["page"] == 9 and state["completed"] > 512:
        raise ValueError("invalid report count")
    if report is not None:
        if (type(report) is not dict or report.keys() not in (PUBLIC, PUBLIC | PRIVATE)
                or type(report["number"]) is not int or not 1 <= report["number"] <= state["completed"] <= 512
                or type(report["winner"]) is not str or report["winner"] not in WINNERS
                or any(type(report[k]) is not bool for k in ("desktop_low", "edge_low"))
                or any(type(report[k]) is not int or not 0 <= report[k] <= 768
                       for k in ("desktop_mib", "edge_mib"))):
            raise ValueError("invalid memory report")
        # The winner uses KiB precision. Rounded MiB values can tie.
        # 按 KiB 判定获选设备，向下取整后的 MiB 读数可能相同。
        d, e = report["desktop_mib"], report["edge_mib"]
        if d != e and report["winner"] != ("desktop" if d > e else "edge"):
            raise ValueError("inconsistent winner")
    return original


class Panel(base.Panel):
    module = "distribution.unified.panel"
    frame_limit = 2048

    def snapshot(self, state):
        _validate(state)
        # Never transmit free text or measurements outside the selected view.
        # 不传递自由文本，仅在报告页传递读数。
        data = None
        if state["page"] == 9 and not state["approval"] and state["report"] is not None:
            data = {k: state["report"][k] for k in PUBLIC}
        return dict(state, report=data)


def pixels(state, side):
    if "desk" in state:
        return workspace.render(side, state["desk"], _validate(state), state["rows"])
    image = base.pixels(_validate(state), side)
    def scale(n):
        return n * side // 800

    def paste(name, x, y, token=0):
        w, h, entries = CELLS[name]
        width, height = scale(w), scale(h)
        size = width * height * 4
        sheet = base._read(name, side, len(entries)*size, ROOT)
        src = entries.index(token) * size
        dst = (scale(y) * side + scale(x)) * 4
        for _ in range(height):
            image[dst:dst+width*4] = sheet[src:src+width*4]
            src += width * 4
            dst += side * 4

    def digits(name, x, y, value):
        for i, digit in enumerate(str(value)):
            paste(name, x + CELLS[name][0]*i, y, digit)

    if state["approval"]:
        paste("consent", 32, 128)
        return image
    if state["page"] != 9:
        paste("link", 10, 474)
        return image
    paste("nav", 10, 84)
    paste("title", 204, 14)
    report = state["report"]
    mode = "saved" if report else "unavailable" if state["completed"] else "empty"
    paste("body", 202, 82, mode)
    if report is not None:
        paste("winner", 230, 136, report["winner"])
        for x, role in ((230, "desktop"), (522, "edge")):
            digits("memory", x, 270, report[role + "_mib"])
            paste("alert", x, 344, report[role + "_low"])
    if mode != "unavailable":
        digits("number", 344, 408, report["number"] if report else 0)
        digits("number", 424, 408, state["completed"])
    paste("access", 542, 408, state["allowed"])
    return image


def build(directory):
    """Only the host builder imports Pillow. / 仅构建端依赖 Pillow。"""
    from PIL import Image
    from ..assistant.assets import Art, AMBER, BLUE, INK, LINE, MUTED, NAVY, TEAL, TILE

    def link(art, y, selected):
        if selected:
            art.box(2, y-18, 160, 36, TILE, 10)
            art.box(2, y-11, 3, 22, TEAL, 2)
        art.label(16, y, 14, "9", TEAL if selected else BLUE)
        art.label(36, y, 16, "报告", TEAL if selected else INK)
        art.label(75, y, 14, "Report", TEAL if selected else MUTED)

    for name, (w, h, tokens) in CELLS.items():
        images = []
        for token in tokens:
            art = Art(w, h, NAVY if name in ("link", "nav", "title", "body", "consent") else TILE)
            box, text = art.box, art.label
            if name == "consent":
                lines = (
                    ("用隔离模拟服务比较本机与已绑定 Edge 的可用内存，通知 Micro。",
                     "Compare available memory on this PC and pinned Edge via an isolated model fixture. Notify Micro."),
                    ("本机保存双方读数和告警。授权跨重启保留，按 R 撤销、轮换身份或耗尽预算后停止。",
                     "Save both readings and alerts locally. Access survives reboot until R, identity rotation or budget exhaustion."),
                    ("模拟微美元   每次预留 320、扣 50。助理每次启动或重启扣 300。",
                     "Simulated µUSD   Each run reserves 320 and costs 50. Assistant startup or restart costs 300."),
                    ("满 40 分钟后首次请求需复评，额外扣 300，余额至少需 620。",
                     "The first request after 40 minutes adds 300 for re-evaluation and requires at least 620."),
                )
                for index, (zh, en) in enumerate(lines):
                    text(12, 17+54*index, 17, zh, limit=712)
                    text(12, 39+54*index, 14, en, MUTED, limit=712)
            elif name == "link":
                link(art, 18, False)
            elif name == "nav":
                for i, (title, en, *_) in enumerate(base.PAGES):
                    y = 30 + 48*i
                    text(16, y, 14, str(i+1), BLUE)
                    text(36, y, 16, title)
                    text(75, y, 14, en, MUTED, limit=86)
                link(art, 408, True)
            elif name == "title":
                text(4, 31, 29, "报告")
                text(78, 34, 22, "Report", MUTED)
            elif name == "body":
                if token == "saved":
                    box(6, 6, 566, 110, TILE, 17)
                    text(28, 32, 16, "可用内存较多   More available memory", BLUE, limit=296)
                    text(548, 32, 15, "O  较旧 Older     N  较新 Newer", TEAL, align="r", limit=222)
                    text(548, 68, 14, "按 KiB 比较", MUTED, align="r")
                    text(548, 89, 14, "Compared in KiB", MUTED, align="r")
                    for x, label in ((6, "桌面端   Desktop"), (298, "边缘端   Edge")):
                        box(x, 134, 274, 178, TILE, 15)
                        text(x+22, 164, 18, label, BLUE)
                        text(x+248, 227, 18, "MiB", MUTED, align="r")
                        box(x+22, 253, 228, 1, LINE)
                elif token == "empty":
                    box(6, 6, 566, 306, TILE, 17)
                    text(289, 114, 26, "暂无已保存报告", align="m")
                    text(289, 156, 20, "No saved reports yet", BLUE, align="m")
                    text(289, 229, 16, "授权后按 Enter 比较内存   Allow, then press Enter",
                         MUTED, align="m", limit=530)
                else:
                    box(6, 6, 566, 306, TILE, 17)
                    text(289, 114, 26, "报告不可用", AMBER, align="m")
                    text(289, 156, 20, "Report history unavailable", AMBER, align="m")
                    text(289, 229, 16, "请退出后检查存储   Quit and inspect storage", MUTED, align="m")
                box(6, 320, 566, 46, TILE, 10)
                if token != "unavailable":
                    text(28, 343, 16, "报告   Report", MUTED, limit=110)
                    text(206, 343, 19, "/", MUTED, align="m")
                else:
                    text(28, 343, 16, "新比较已停用   New runs blocked", AMBER)
            elif name == "winner":
                text(0, 22, 24, WINNERS[token], TEAL, limit=w)
            elif name in ("number", "memory"):
                text(w//2, h//2, 22 if name == "number" else 42, token, align="m", limit=w)
            elif name == "alert":
                text(0, 19, 16, "内存偏低   Low memory" if token else "正常   Normal",
                     AMBER if token else TEAL, limit=w)
            elif name == "access":
                text(4, 17, 16, "已授权   Access on" if token else "未授权   Access off",
                     TEAL if token else AMBER, limit=w-4)
            images.append(art.image)
        for side in base.SIZES:
            size = w*side//800, h*side//800
            data = b"".join(im.resize(size, Image.Resampling.LANCZOS).tobytes("raw", "BGRA")
                            for im in images)
            (directory / f"{name}-{side}.bgra.z").write_bytes(zlib.compress(data))


if __name__ == "__main__":
    if len(sys.argv) == 2:
        build(Path(sys.argv[1]))
    elif len(sys.argv) == 1:
        base._serve(pixels, frame_limit=Panel.frame_limit)
    else:
        sys.exit(2)
