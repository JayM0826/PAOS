#!/usr/bin/env python3
"""Offline host preview. Run python -B tools/preview_desk.py from the checkout.
离线主机预览。仅使用虚构数据，主页按 Esc 退出，不启动操作系统。
"""
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True

import argparse
import os
import re
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from distribution.unified import workspace
from distribution.unified.desk import Desk


# Synthetic saved comparisons, independent of this host. / 虚构的历史记录，与本机无关。
ROWS = [
    dict(number=i, winner="desktop" if d > e else "edge",
         desktop_mib=d, edge_mib=e, desktop_low=d < 154, edge_low=e < 154)
    for i, (d, e) in enumerate(((324, 425), (382, 299), (416, 197), (438, 115)), 1)
]
STATE = dict(ram_only=True, generation=1, boots=1, completed=len(ROWS), remaining=6, credit=1920,
             worker=1, approval=False, allowed=False, blocked=False, edge=False,
             page=1, device="0"*16, latest="desktop", route="online-fixture", status="ready")


def key_for(keysym):
    if keysym == "Escape":
        return "esc"
    if keysym in ("F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9", "Left", "Right", "Up", "Down",
                  "BackSpace", "space") or (
            len(keysym) == 1 and keysym.isascii() and keysym.isalnum()):
        return keysym.lower()
    return None


def frame(desk, side):
    """Convert BGRX to an in-memory Tk PPM. / 在内存中将 BGRX 转为 Tk PPM。"""
    source = workspace.render(side, desk.snapshot(ROWS), STATE, ROWS)
    rgb = bytearray(len(source)//4 * 3)
    rgb[0::3], rgb[1::3], rgb[2::3] = source[2::4], source[1::4], source[0::4]
    return f"P6\n{side} {side*3//4}\n255\n".encode("ascii") + rgb


def local_screen(platform, display):
    if platform in ("win32", "darwin"):
        return None
    if not re.fullmatch(r":[0-9]{1,5}(?:[.][0-9]{1,2})?", display):
        raise SystemExit("A local X11 display is required.")
    return display


def show(desk, side):
    screen = local_screen(sys.platform, os.environ.get("DISPLAY", ""))
    try:
        import tkinter as tk
    except ImportError:
        raise SystemExit("A Python installation with Tk is required.") from None

    class Window(tk.Tk):
        def readprofile(self, *args):
            # Skip optional startup scripts in the user's home. / 跳过家目录的启动脚本。
            pass

    try:
        root = Window(screenName=screen)
    except tk.TclError:
        raise SystemExit("A working graphical display and Tk are required.") from None
    root.title("PAOS | Offline host preview")
    root.resizable(False, False)
    tk.Label(root, text="HOST PREVIEW    /    Synthetic data    /    No OS boot, network or grants",
             bg="#102737", fg="#7ae6ca", pady=8).pack(fill="x")
    panel = tk.Label(root, borderwidth=0, highlightthickness=0, padx=0, pady=0)
    panel.pack()
    tk.Label(root, text="Dashboard unavailable. Esc on Home closes the preview. Notes and documents stay in memory.",
             bg="#102737", fg="white", pady=8).pack(fill="x")

    def draw():
        panel.image = tk.PhotoImage(master=root, data=frame(desk, side), format="PPM")
        panel.configure(image=panel.image)

    def press(event):
        key = key_for(event.keysym)
        if key is None or event.state & 0x4:  # Ignore Ctrl combinations. / 忽略 Ctrl 组合键。
            return
        desk.handle(key)
        if desk.active:
            draw()
        else:
            root.destroy()

    draw()
    root.bind("<KeyPress>", press)
    root.mainloop()


def main():
    parser = argparse.ArgumentParser(description="Offline PAOS host preview with synthetic data.")
    parser.add_argument("--side", type=int, choices=(800, 1200), default=800)
    parser.add_argument("--check", action="store_true", help="Render without opening a window.")
    args = parser.parse_args()
    desk = Desk()
    desk.handle("f1")
    if args.check:
        frame(desk, args.side)
        print("Offline host preview rendered in memory.")
    else:
        show(desk, args.side)


if __name__ == "__main__":
    main()
