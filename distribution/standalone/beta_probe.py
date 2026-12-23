"""Cold-boot work folder and statistics probe on disposable QEMU state.
可丢弃 QEMU 状态盘的工作目录与统计冷启动探针。
"""
from . import disk, persistent


SCHEMA = "paos.standalone.beta_probe.v1"
SAVE = ("f8", "w", "n", *"demo", "f6", *"hello", "spc", "4", "2", "f6", "esc", "esc")
OPEN = ("f8", "w", "s", "esc", "esc")


def _frame(frame, mode, status, empty=False):
    # Fixed expected values, independent of the guest's statistics and editor logic.
    # 预期值固定，不复用来宾统计和编辑器逻辑。
    text = "hello 42" if mode == "edit" else ""
    doc = dict(folder="work", mode=mode, status=status, names=[] if empty else ["demo"],
               index=0, name="", text=text, cursor=len(text))
    if mode == "stats":
        doc["stats"] = dict(characters=8, words=2, lines=1, digits=2)
    persistent._compare_frame(frame, doc)


def exercise(usb, state, folder, saving):
    if saving:
        steps = SAVE
        views = {2: ("list", "ready", True), 16: ("edit", "dirty"), 17: ("list", "saved")}
    else:
        steps = OPEN
        views = {2: ("list", "ready"), 3: ("stats", "ready")}
    return persistent._boot(usb, state, folder, saving, steps, views, _frame)


def _sessions(usb, evidence):
    return persistent._pair(usb, evidence, exercise, disk.decode_folders,
                            {"root": {}, "work": {"demo": "hello 42"}})


def verify(image, pin, evidence):
    return persistent._verify(image, pin, evidence, _sessions, SCHEMA)


if __name__ == "__main__":
    persistent._main(verify, __doc__)
