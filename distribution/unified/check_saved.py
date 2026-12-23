"""Check the scripted Notes frames before and after reboot. / 核对重启前后的便签演示画面。"""
import argparse
from pathlib import Path

from .check_showcase import visible
from .workspace import render


def check(root):
    """Use fixed expectations independent of the guest editor. / 按独立于来宾编辑器的预期核验。"""
    frames = ((1, 5, "dirty"), (1, 6, "saved"), (1, 7, "disabled"),
              (1, 8, "saved"), (2, 1, "ready"))
    for launch, index, status in frames:
        path = root / f"launch-{launch:02d}" / f"{index:03d}-desk-notes.ppm"
        side, actual = visible(path)
        text = "" if status == "disabled" else "paos"
        note = dict(slot=1, text=text, cursor=len(text), counts=[len(text), 0, 0])
        desk = dict(app="notes", offset=0, notes=note, storage=status)
        expected = render(side, desk, {}, [])
        if any(actual[i::3] != expected[2-i::4] for i in range(3)):
            raise ValueError(f"unexpected Notes frame {launch}/{index}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    try:
        check(parser.parse_args().root)
    except (OSError, ValueError):
        parser.exit(1, "FAIL Notes frame check / 便签画面核验失败\n")
    print("PASS 5 Notes frames / 便签画面")
