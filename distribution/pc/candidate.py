"""Check a stationary, extracted PC Live CI export against independent pins.
离线校验静止目录中的完整仿真记录。不能证明来源、签名或实机状态。
"""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import stat
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True

if __package__:
    from . import boot_records
    from . import question_test as question, readiness as r, visual
else:
    import boot_records
    import question_test as question
    import readiness as r
    import visual


BLOCKED = dict(r.target.BLOCKED, signature="not_verified")
NAV = ("home", "device", "tasks", "services", "return", "refresh", "back")
QUERY = ("first", "cancel", "confirm", "result", "manual", "refresh")
VISUAL = ("home", "home-zh", "home-en", "tasks", "services", "device",
          "refresh", "text", "text-tasks", "text-home")
CRASH = ("home", "device", "text-tasks", "text-home")
SYSTEM = ("en", "zh", "text")
EXTRA = ("inputs.sha256", "environment-image.txt", "environment.log", "tests.log",
         "smoke.log", "first.log", "second.log", "boot.log", "smoke/container-build-lock.txt",
         "smoke/packages.txt", "smoke/display.txt", "smoke/intent-manifest.json", "smoke/serial.log")
EMPTY = ("evidence/missing-serial.log", "evidence/damaged-serial.log")
LAB_ONLY = {"lab-init", "lab-load", "lab-data", "lab-drivers", "lab-initrd.gz", "state.fat",
            "lab_guest.py", "receipts.py", "state_lab.py", "state_pack.py",
            "crash_fixture.c", "crash_probe.py"}
PYTHON = re.compile(r"(?:pythonw?|pypy)(?:\d+(?:\.\d+)*)?[dmtu]*(?:\.exe)?"
                    r"|libpython[\d.]*[dmtu]*\.so(?:\.\d+)*")


def inventory(root, files):
    """Only ci.sh output names. Never open labels supplied by the archive.
    仅访问脚本规定的路径。失败介质的空串口日志也必须在清单内。
    """
    names = {*EXTRA, *EMPTY, "paos-live-x86_64.img", "source.txt", "result.txt",
             "rebuild.sha256", "smoke/boot-inputs.sha256"}
    for stage in ("first", "second"):
        names.update(stage + "/" + item for item in (*r.AUXILIARY, "image.sha256"))
    names.update("evidence/" + page + ".json" for page in
                 ("boot", "protection", "rescue", "question", "visual", "crash", "state-lab", "system"))
    names.update(f"evidence/{label}-serial.log" for label in ("main", "protected", "crash"))
    for prefix, pages in (("", NAV), ("query-", QUERY), ("visual-", VISUAL), ("crash-", CRASH),
                          ("system-", SYSTEM),
                          ("", ("protected-device", "protected-text", "missing-firmware", "damaged-firmware"))):
        names.update(f"evidence/{prefix}{page}.png" for page in pages)
    r.require(files.hashes.keys() == {"./" + name for name in names})
    names.add("SHA256SUMS")
    dirs = {"smoke", "first", "second", "evidence"}
    for folder in ("", *dirs):
        expected = {name.split("/")[-1] for name in names if name.rpartition("/")[0] == folder}
        if not folder:
            expected.update(dirs)
        for entry in (root / folder).iterdir():
            r.require(entry.name in expected)
            expected.remove(entry.name)
            info = entry.lstat()
            r.require(not getattr(info, "st_file_attributes", 0) & 0x400)
            if not folder and entry.name in dirs:
                r.require(stat.S_ISDIR(info.st_mode))
            else:
                r.require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
        r.require(not expected)
    for path in (*EXTRA, *EMPTY):
        if path in EMPTY or (path in ("first.log", "second.log") and not (root / path).lstat().st_size):
            r.require((root / path).lstat().st_size == 0
                      and files.hashes["./" + path] == hashlib.sha256(b"").hexdigest())
        else:
            files.read(path, 16 * r.LIMIT)


def screen(files, name, graphical):
    """Check the PNG before decoding it. No local font or display required."""
    from PIL import Image

    data = files.read("evidence/" + name + ".png", 16 * r.LIMIT)
    r.require(data.endswith(b"\x00\x00\x00\x00IEND\xaeB\x60\x82"))
    with Image.open(BytesIO(data), formats=["PNG"]) as pic:
        r.require(pic.mode == "RGB" and not pic.is_animated
                  and 320 <= pic.width <= 2560 and 200 <= pic.height <= 1600)
        pic.verify()
    with Image.open(BytesIO(data), formats=["PNG"]) as pic:
        image = pic.copy()
    if graphical is None:  # Firmware or confirmation dialog without an active tab
        r.require(max(image.convert("L").histogram()) < image.width * image.height - 256)
    else:
        visual.frame(image, graphical)
    return image


def check_production(names):
    """Inspect labels only. Build helpers such as disk.py and font.py remain valid.
    只检查清单标签，不按标签打开文件，也不限定常规驱动或构建脚本的集合。
    """
    for name in names:
        for part in name.lower().replace("\\", "/").split("/"):
            part = re.sub(r"(?:\.cpython-\d+(?:\.opt-\d+)?)?\.py[co]$", ".py", part)
            r.require(part not in LAB_ONLY and not PYTHON.fullmatch(part))


def check_inputs(files):
    inputs = r.checksums(files.read("first/inputs.sha256"))
    # readiness.check_build already requires identical input and component
    # manifests, covered by both independently rebuilt image manifests.
    check_production(inputs)
    check_production(r.checksums(files.read("first/components.sha256")))
    source = r.checksums(files.read("inputs.sha256"))
    smoke = r.checksums(files.read("smoke/boot-inputs.sha256"))
    font = "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"
    docker = "distribution/pc/Dockerfile"
    r.require(source.keys() == {"target/debug/paos", "Cargo.lock", "rust-toolchain.toml",
                                "distribution/pc/ci.sh", docker})
    r.require({"distribution/pc/ui.c", "distribution/pc/query.c",
               "distribution/pc/system_status.h"} <= inputs.keys()
              and source[docker] == inputs[docker] and inputs[font] == smoke[font]
              and inputs["container-build-lock.txt"] == files.hashes["./smoke/container-build-lock.txt"])
    manifest = r.load(files.read("smoke/intent-manifest.json"))
    r.same([manifest[k] for k in ("service", "standard", "local_only", "charge")],
           ["paos.local.intent", "status-v1", True, 0])


def processes(tasks, services, before, after):
    a = re.fullmatch(r"PC TASKS ms=([1-9]\d*) pid=([1-9]\d*) count=([1-9]\d*)", tasks)
    b = re.fullmatch(r"PC SERVICES ms=([1-9]\d*) pid=([1-9]\d*) init=1 model=1", services)
    r.require(a and b and a[2] == b[2] and before["ms"] <= int(a[1]) <= int(b[1]) <= after["ms"])
    return int(a[2]), int(a[3])


class Transcript:
    """Replay the same query state machine as CI without launching a VM."""

    def __init__(self, files, sample):
        self.files, self.sample = files, sample
        self.log = files.read("evidence/main-serial.log").decode("ascii").splitlines()
        # readiness.check_console has verified through the return to Home.
        self.cursor = self.log.index(question.read_mark(2)) + 5

    def lines(self):
        return self.log[:self.cursor]

    def key(self, key):
        pass  # Only the recorded effects of keys are available offline.

    def wait(self, prefix):
        r.require(self.cursor < len(self.log) and self.log[self.cursor].startswith(prefix))
        self.cursor += 1
        return self.log[self.cursor - 1]

    def expect(self, *markers):
        for marker in markers:
            r.require(self.wait("PC ") == marker)

    def gui(self, page):
        self.expect("PC GUI")
        return self.wait("PC " + page + " ")

    def shot(self, name):
        return screen(self.files, name, None if name in ("query-first", "query-confirm") else True)


def check_session(files, boot):
    first, _, second = boot["samples"]
    vm = Transcript(files, second)
    log = vm.lines()
    tasks, = (line for line in log if line.startswith("PC TASKS "))
    services, = (line for line in log if line.startswith("PC SERVICES "))
    pid, _ = processes(tasks, services, first, second)
    report, frames = question.dialogue(vm)
    report["memory_pixels_sha256"] = question.check_frames(frames, visual.memory_crop)
    r.same(r.load(files.read("evidence/question.json")), report)
    fourth = report["refresh"]
    # No intervening reads, duplicate permission grants or new sessions.
    vm.expect("PC GUI", "PC HOME", "PC GUI", "PC HOME")
    tasks, services = vm.gui("TASKS"), vm.gui("SERVICES")
    r.require(visual.parse_sample(vm.gui("DEVICE")) == fourth)
    vm.expect(question.read_mark(5))
    updated = vm.gui("DEVICE")
    fifth = visual.parse_sample(updated)
    visual.refreshed(fourth, fifth)
    r.require(fifth["ms"] <= 900_000)
    console, count = processes(tasks, services, fourth, fifth)
    vm.expect("PC TEXT", updated, "PC TEXT", "PC TASKS", "PC TEXT", "PC HOME",
              "PC STOP", r.protection.END)
    r.require(pid == console and vm.cursor == len(vm.log))

    home = frames["cancel"]
    previous = device = None
    for name in (*NAV, *("visual-" + page for page in VISUAL)):
        frame = screen(files, name, not name.startswith("visual-text"))
        if name in ("home", "back", "visual-home", "visual-home-en"):
            r.require(frame == home)
        if previous is not None and name != "visual-home":
            visual.changed(previous, frame, 20 if name.endswith("refresh") else 256)
        if name == "device":
            device = frame
        if name == "return":
            r.require(frame == device)
        if name == "refresh":
            r.require(visual.memory_crop(frame) == visual.memory_crop(frames["first"]))
        if name == "visual-device":
            r.require(frame == frames["refresh"])
        previous = frame
    r.same(r.load(files.read("evidence/visual.json")), dict(
        resolution=list(home.size), languages=["en", "zh"], console_pid=console, tasks=count,
        model_present=True, previous=fourth, refreshed=fifth, text_navigation=True, physical="not_run"))


def check_crash(files, boot):
    if __package__:
        from . import crash_probe
    else:
        import crash_probe

    data = r.load(files.read("evidence/crash.json"))
    lines = files.read("evidence/crash-serial.log").decode("ascii").splitlines()
    sample = crash_probe.verify_log(lines, True)
    r.require(type(data["usb_bytes_read"]) is int and data["usb_bytes_read"] > 0
              and r.digest(data["probe_image_sha256"]) != boot["image_sha256"])
    r.same(data, dict(usb_bytes_read=data["usb_bytes_read"], firmware_sha256=boot["firmware_sha256"],
                      initial_vars_sha256=boot["initial_vars_sha256"], image_sha256=boot["image_sha256"],
                      probe_image_sha256=data["probe_image_sha256"], sample=sample, fault="SIGBUS",
                      signal_observed=True, automatic_text=True, keys="1120q",
                      shutdown="guest-shutdown", physical="not_run"))
    previous = None
    for page in CRASH:
        frame = screen(files, "crash-" + page, page == "home")
        if previous is not None:
            visual.changed(previous, frame)
        previous = frame


def check_system(files, boot):
    """Bind the independent system page run to the same USB and firmware.
    核对系统页独立启动的介质和固件。离线比对数值区域，具体字形由来宾测试核验。
    """
    data = r.load(files.read("evidence/system.json"))
    r.require(type(data) is dict and type(data.get("usb_bytes_read")) is int
              and data["usb_bytes_read"] > 0 and type(data.get("samples")) is list
              and len(data["samples"]) == 2)
    samples = data["samples"]
    r.require(all(type(row) is dict and type(row.get("ms")) is int for row in samples)
              and 0 < samples[0]["ms"] < samples[1]["ms"] <= 900_000)
    en, zh, text = (screen(files, "system-" + page, page != "text") for page in SYSTEM)
    # screen() verifies the original PNG bytes against these manifest entries.
    # screen() 已校验 PNG 原始文件摘要。按固定文件名比对，不从报告读取路径。
    hashes = {f"system-{page}.png": files.hashes[f"./evidence/system-{page}.png"] for page in SYSTEM}
    r.same(data, dict(image_sha256=boot["image_sha256"], firmware_sha256=boot["firmware_sha256"],
                      initial_vars_sha256=boot["initial_vars_sha256"], usb_bytes_read=data["usb_bytes_read"],
                      keys="4rltq", resolution=list(en.size), languages=["en", "zh"], screens_sha256=hashes,
                      samples=[dict(ms=row["ms"], interfaces=0, mounts=0, swaps=0, state_kib=65536)
                               for row in samples],
                      text_navigation=True, shutdown="guest-shutdown", physical="not_run"))
    visual.changed(en, zh)
    visual.changed(zh, text)
    # R refreshes once. Switching language keeps all four displayed numbers.
    # R 刷新一次，切换语言时四个数字不变。前三格为零，第四格为内存状态区容量。
    fields = []
    for x, baseline in ((40, 286), (400, 286), (40, 391), (400, 391)):
        box = (x, baseline - 36, x + 310, baseline + 6)
        field = visual.crop(en, *box)
        r.require(field == visual.crop(zh, *box) and sum(field.convert("L").histogram()[128:]) > 32)
        fields.append(field)
    r.require(fields[0] == fields[1] == fields[2] and fields[3] != fields[0])

    # A dark background and several lines distinguish a console from a cursor.
    # 文本页应有深色背景和多行内容，不能只有光标。
    gray = text.convert("L")
    rows = gray.point(lambda v: 255 if v >= 128 else 0).getprojection()[1]
    bands = sum(current and not prior for prior, current in zip([0] + rows, rows))
    r.require(bands >= 4 and sum(gray.histogram()[:32]) * 4 > gray.width * gray.height * 3)


def check_state_lab(files):
    """Match the two guest boots, never infer persistence on the Live image.
    只核对独立诊断盘的两次启动，不能据此认定正式镜像已持久化。
    """
    data = r.load(files.read("evidence/state-lab.json"))
    rescue = r.load(files.read("evidence/rescue.json"))
    sums = r.checksums(files.read("first/image.sha256"))
    initrd = r.digest(data["initrd_sha256"])
    r.require(initrd != rescue["initrd_sha256"] and initrd not in sums.values())
    r.same(data, dict(scope="isolated-emulation", boot="direct-kernel",
                      kernel_sha256=sums["esp/boot/vmlinuz"], initrd_sha256=initrd,
                      disk_bytes=64 * 1024**2, filesystem="FAT32", physical="not_run",
                      boots=["PAOS STATE COMMITTED 1 1 1", "PAOS STATE REPLAY 1 1 1 REVOKED"],
                      exit_codes=[0, 0]))


def review(root, commit, sha):
    r.require(type(commit) is str and re.fullmatch("[0-9a-f]{40}", commit) and r.digest(sha))
    r.require(root.is_absolute() and not str(root).startswith(("//", "\\\\"))
              and ".." not in root.parts and all(":" not in p for p in root.parts[1:]))
    files = r.Archive(root)
    inventory(root, files)
    # A complete standard boot cannot stand in for the other two boots.
    # 常规启动成功不能替代无串口和系统页两次独立启动。
    boot_records.verify(files.read("boot.log", boot_records.LIMIT), sha)
    base = r.review(root, commit, sha)
    r.require(base["packet"] == "emulation_records_matched" and base["display"] == "PC GUI")
    check_inputs(files)
    check_state_lab(files)
    boot = r.load(files.read("evidence/boot.json"))
    check_session(files, boot)
    check_system(files, boot)
    check_crash(files, boot)
    for label in ("missing", "damaged"):
        screen(files, label + "-firmware", None)
    visual.changed(screen(files, "protected-device", True), screen(files, "protected-text", False))
    return dict(BLOCKED, packet=base["packet"], commit=commit, image_sha256=sha,
                gui="matched", query="matched", crash_recovery="matched", state_lab="matched", system="matched")


def main():
    parser = r.Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--commit", required=True, action="append")
    parser.add_argument("--image-sha256", required=True, action="append")
    try:
        args = parser.parse_args()
        commit, = args.commit
        sha, = args.image_sha256
        packet = review(args.archive, commit, sha)
    except Exception:  # Fail closed even on decoder errors. Never print private paths or content.
        print(json.dumps(dict(BLOCKED, packet="rejected"), sort_keys=True))
        return 1
    print(json.dumps(packet, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
