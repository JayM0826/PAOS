"""Keyboard workspace for the Full framebuffer. / Full 帧缓冲键盘桌面。"""
from . import devices, insights
from .raster import Canvas


PAPER, WHITE, RULE = 0xEEF3F4, 0xFFFFFF, 0xD8E3E5
INK, MUTED, NAVY = 0x102D3C, 0x496374, 0x102737
TEAL, MINT, ALERT = 0x006B64, 0x7AE6CA, 0xAE421E
APPS = {
    "notes": ("Three notes", 0x955814, 0xFFF0CF),
    "insights": ("Memory trends", TEAL, 0xD6F5E9),
    "devices": ("Device status", 0x3157A8, 0xE2ECFF),
    "files": ("Recent reports", 0x6948A2, 0xEEE7FF),
}
STORAGE = {
    "ready": "Ready to save",
    "saved": "Saved",
    "dirty": "Unsaved changes",
    "disabled": "Notes disabled",
    "error": "Storage error",
}


def _icon(c, x, y, app):
    _, ink, tint = APPS[app]
    c.rect(x, y, 48, 48, tint, 12)
    if app == "notes":
        c.rect(x+13, y+10, 22, 28, ink, 3)
        for dy, length in ((17, 14), (23, 14), (29, 9)):
            c.rect(x+17, y+dy, length, 2, tint)
    elif app == "insights":
        for i, height in enumerate((13, 22, 17, 27)):
            c.rect(x+11+i*7, y+37-height, 5, height, ink, 2)
    elif app == "devices":
        c.rect(x+9, y+12, 26, 20, ink, 3)
        c.rect(x+12, y+15, 20, 14, tint)
        c.rect(x+16, y+34, 9, 3, ink)
        c.rect(x+26, y+19, 15, 21, tint, 3)
        c.rect(x+28, y+21, 11, 17, ink, 2)
        c.rect(x+32, y+34, 3, 2, tint)
    else:
        c.rect(x+9, y+13, 13, 12, ink, 3)
        c.rect(x+9, y+17, 30, 19, ink, 3)
        c.rect(x+12, y+21, 24, 2, tint)


def _rail(c, app):
    c.rect(0, 0, 184, 600, NAVY)
    for i in range(4):
        c.rect(23+i%2*15, 32+i//2*15, 12, 12, WHITE if i == 3 else MINT, 3)
    c.text(66, 35, "PAOS", WHITE, 3)
    c.text(24, 106, "WORKSPACE", MINT)
    for i, name in enumerate(("home", *APPS), 1):
        y = 92 + i*58
        active = app == name
        if active:
            c.rect(10, y-17, 164, 48, MINT, 10)
        c.text(22, y, f"F{i}", INK if active else 0x94B9C6)
        c.text(62, y, name.title(), INK if active else WHITE)
    c.rect(22, 504, 140, 2, 0x345060)
    c.text(22, 529, "ESC", MINT)
    c.text(22, 557, "Dashboard" if app == "home" else "Home", WHITE)


def _home(c):
    c.rect(212, 28, 560, 164, 0x10494E, 18)
    c.text(242, 66, "Desktop", WHITE, 5)
    c.text(242, 132, "Press 1 to 4 to open", MINT)
    # Pixel sunset over water. / 像素风水面落日。
    c.circle(661, 100, 46, 0xFFCF84)
    for i in range(5):
        c.rect(609, 112+i*8, 104, 2+i, 0x10494E)
    for i, width in enumerate((160, 94, 52)):
        c.rect(661-width//2, 146+i*9, width, 3, MINT, 1)
    for x, y in ((565, 84), (727, 53), (591, 56), (737, 104)):
        c.rect(x-4, y-1, 10, 2, WHITE)
        c.rect(x, y-5, 2, 10, WHITE)
    for i, (app, (label, ink, tint)) in enumerate(APPS.items()):
        x, y = 212+i%2*288, 212+i//2*190
        c.rect(x, y, 272, 172, RULE, 16)
        c.rect(x, y, 272, 169, WHITE, 16)
        _icon(c, x+22, y+18, app)
        c.rect(x+214, y+22, 36, 32, tint, 8)
        c.text(x+227, y+31, str(i+1), ink)
        c.text(x+24, y+85, app.title(), INK, 3)
        c.text(x+24, y+128, label, MUTED)


def _notes(c, note, storage):
    if storage in ("disabled", "error"):
        c.rect(212, 126, 560, 180, WHITE, 16)
        disabled = storage == "disabled"
        c.text(244, 168, STORAGE[storage], INK if disabled else ALERT, 3)
        if disabled:
            c.text(244, 234, "F7  Restore notes", TEAL)
        else:
            c.text(244, 234, "Notes unavailable this session", MUTED)
        return
    if storage is not None:
        c.rect(440, 40, 332, 44, WHITE, 10)
        c.text(456, 55, "F6 Save note", TEAL)
        c.text(636, 55, "F7 Disable", INK)
    for i, count in enumerate(note["counts"]):
        x = 212 + i*190
        active = note["slot"] == i+1
        c.rect(x, 126, 180, 56, TEAL if active else WHITE, 12)
        c.text(x+16, 147, f"Note {i+1}", WHITE if active else INK)
        c.text(x+140, 147, f"{count:2}", MINT if active else MUTED)
    text = note["text"]
    c.rect(212, 198, 560, 260, WHITE, 16)
    for i in range(4):
        y = 226 + i*49
        c.rect(244, y+32, 496, 2, RULE)
        if i*24 < len(text):
            c.text(250, y, text[i*24:(i+1)*24], INK, 3)
    row, col = divmod(note["cursor"], 24)
    c.rect(247+col*18, 222+row*49, 3, 29, TEAL)
    status = STORAGE[storage] if storage is not None else "RAM only"
    c.text(244, 421, status, ALERT if storage == "dirty" else TEAL)
    c.text(642, 421, f"{len(text):2} / 90", ALERT if len(text) == 90 else TEAL)
    c.text(220, 489, "Up/Down  Switch note    Left/Right  Move", INK)
    c.text(220, 528, "Letters, digits, space    Backspace  Erase", MUTED)


def _details(c, lines):
    c.rect(212, 126, 560, 374, WHITE, 16)
    for i, label in enumerate(lines):
        y = 156 + i*70
        if i:
            c.rect(240, y-28, 504, 2, RULE)
        c.text(240, y, label, TEAL if i == 0 else INK)
    c.text(220, 538, "Read only", MUTED)


def _files(c, rows, offset):
    c.rect(212, 126, 560, 374, WHITE, 16)
    if not rows:
        c.text(244, 166, "No recent reports", INK, 3)
        return
    report = rows[-1-offset]
    c.text(244, 158, f"Report {report['number']}", INK, 3)
    c.text(640, 162, f"{len(rows)-offset} of {len(rows)}", TEAL)
    c.text(244, 210, "Available memory", MUTED)
    for i, role in enumerate(("desktop", "edge")):
        x = 244 + i*256
        c.rect(x, 248, 240, 130, PAPER, 12)
        c.text(x+20, 266, role.title(), MUTED)
        c.text(x+20, 304, f"{report[role+'_mib']} MiB", INK, 3)
        low = report[role+"_low"]
        c.text(x+20, 346, "Below 20%" if low else "At least 20%", ALERT if low else TEAL)
    c.text(244, 422, "Most available", MUTED)
    c.text(590, 418, report["winner"].title(), TEAL, 3)
    if offset+1 < len(rows):
        c.text(220, 538, "Left  Older", INK)
    if offset:
        c.text(630, 538, "Right  Newer", INK)


def render(side, desk, state, rows):
    """Paint a validated workspace snapshot. / 绘制经校验的桌面快照。"""
    app = desk["app"]
    c = Canvas(side, PAPER)
    _rail(c, app)
    if app == "home":
        _home(c)
    else:
        _icon(c, 212, 38, app)
        c.text(280, 48, app.title(), INK, 4)
        if app == "notes":
            _notes(c, desk["notes"], desk.get("storage"))
        elif app == "files":
            _files(c, rows, desk["offset"])
        elif app == "insights":
            _details(c, insights.lines(rows))
        else:
            _details(c, devices.lines(state))
    return c.image
