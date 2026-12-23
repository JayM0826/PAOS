"""Check synthetic Documents and Apps frames. / 核对合成文档和应用管理画面。"""
import argparse
from pathlib import Path

from .check_showcase import visible
from .workspace import render


def check(root):
    """Fixed expectations independent of editor and catalog transitions.
    固定预期独立于编辑器与应用管理的状态迁移。
    """
    edit = dict(mode="edit", names=["demo"], index=0, name="", text="paos", cursor=4, status="ready")
    saved = dict(edit, mode="list", text="", cursor=0, status="saved")
    enabled = dict(index=4, states=["enabled"]*5, confirm=False)
    disabled = dict(enabled, states=["enabled"]*4 + ["disabled"])
    frames = ((1, 11, "documents", dict(edit, status="dirty")),
              (1, 12, "documents", saved),
              (1, 18, "apps", disabled),
              (1, 19, "apps", disabled),
              (1, 20, "apps", enabled),
              (1, 22, "documents", edit),
              (2, 2, "documents", edit))
    for launch, index, app, snapshot in frames:
        path = root / f"launch-{launch:02d}" / f"{index:03d}-desk-{app}.ppm"
        side, actual = visible(path)
        expected = render(side, {"app": app, app: snapshot}, {}, [])
        if any(actual[i::3] != expected[2-i::4] for i in range(3)):
            raise ValueError(f"unexpected {app} frame {launch}/{index}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    try:
        check(parser.parse_args().root)
    except (OSError, ValueError):
        parser.exit(1, "FAIL Documents frame check / 文档画面核验失败\n")
    print("PASS 7 Documents and Apps frames / 文档和应用管理画面")
