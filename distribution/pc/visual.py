"""Native PC Live QMP verification / 访客图形界面键盘与帧缓冲验收。"""
import json
import re


def require(value, error):
    if not value:
        raise RuntimeError(error)


def geometry(image):
    w, h = image.size
    require(800 <= w <= 1920 and 600 <= h <= 1080, "unsupported guest resolution")
    scale = 3 if w >= 1200 and h >= 900 else 2
    return (w - 752 * scale // 2) // 2, (h - 560 * scale // 2) // 2, scale


def crop(image, x1, y1, x2, y2):
    x, y, s = geometry(image)
    return image.crop((x + x1*s//2, y + y1*s//2, x + x2*s//2, y + y2*s//2))


def memory_crop(image):
    """The same four fields are shown on confirmation, result and device."""
    return crop(image, 24, 215, 728, 412)


def changed(before, after, threshold=256):
    from PIL import ImageChops

    require(before.size == after.size, "guest screen size changed")
    delta = ImageChops.difference(before, after).convert("L")
    require(sum(delta.histogram()[16:]) > threshold, "stale guest screen")


def frame(image, graphical):
    # Require real content and an active navigation tab. A cursor or plain
    # background is insufficient. / 仅光标或纯色背景不能作为画面证据。
    geometry(image)
    area = image.width * image.height
    require(max(image.convert("L").histogram()) < area - 512, "blank framebuffer")
    colors = crop(image, 0, 68, 752, 120).convert("RGB").getcolors(65536)
    accent = sum(n for n, (r, g, b) in (colors or [])
                 if r < 115 and g > 200 and 165 < b < 220)
    require((accent > 4000) == graphical, "unexpected text or graphics mode")


def displayed(image, text, x, baseline, width, size=36):
    """Compare visible glyphs with the guest log, without an OCR dependency."""
    from PIL import Image, ImageFont
    from font import FONT

    left, top, s = geometry(image)
    face = ImageFont.truetype(FONT, size*s//2, layout_engine=ImageFont.Layout.BASIC)
    x0, y0 = left + x*s//2, top + baseline*s//2
    height = size*s//2
    box = (x0 - 2, y0 - height, x0 + width*s//2, y0 + 7*s//2)
    actual = image.crop(box).convert("L")
    expected = Image.new("L", actual.size)
    pen = 2
    for char in str(text):
        mask, (dx, dy) = face.getmask2(char, mode="L", anchor="ls")
        if mask.size[0] and mask.size[1]:
            expected.paste(Image.frombytes("L", mask.size, bytes(mask)), (pen + dx, height + dy))
        pen += round(face.getlength(char))
    # Ignore minor RGB conversion differences and compare solid ink + empty
    # areas. Include the rest of the row to catch trailing or stale digits.
    errors = sum((want >= 210 and seen < 150) or (want <= 25 and seen > 135)
                 for want, seen in zip(expected.tobytes(), actual.tobytes()))
    require(errors <= 3, "screen disagrees with guest data")


def memory(image, sample):
    for field, x, y in (("total", 40, 286), ("available", 400, 286),
                        ("id", 40, 391), ("ms", 400, 391)):
        displayed(image, sample[field], x, y, 310)


def parse_sample(line):
    match = re.fullmatch(r"PC DEVICE id=([1-9]\d{0,5}) ms=([1-9]\d{0,9}) "
                         r"total=([1-9]\d{0,9}) available=(0|[1-9]\d{0,9})", line)
    require(match, "invalid guest memory sample")
    sample = dict(zip(("id", "ms", "total", "available"), map(int, match.groups())))
    require(sample["available"] <= sample["total"], "invalid available memory")
    return sample


def refreshed(before, after):
    require(after["id"] == before["id"] + 1 and after["ms"] > before["ms"]
            and after["total"] == before["total"], "stale or inconsistent refresh")


def run(vm, evidence):
    """Begin at graphical Home and leave a responsive text Home for shutdown."""
    require([s for s in vm.lines() if s.startswith("PC ")][-2:] == ["PC GUI", "PC HOME"],
            "graphical home missing")
    original = vm.shot("visual-home")
    frame(original, True)
    previous = original

    def step(key, page, name, gui=True):
        nonlocal previous
        vm.key(key)
        mode = vm.wait("PC ")
        if key == "r" and mode.startswith("PC READ "):
            require(mode == f'PC READ count={vm.sample["id"] + 1} source=/proc/meminfo',
                    "unaccounted target read")
            mode = vm.wait("PC ")
        require(mode == ("PC GUI" if gui else "PC TEXT"), "wrong display after key " + key)
        line = vm.wait("PC ")
        require(line.split(" ", 2)[:2] == ["PC", page], "wrong keyboard destination")
        image = vm.shot("visual-" + name)
        frame(image, gui)
        changed(previous, image, 20 if key == "r" else 256)
        previous = image
        return image, line

    zh, _ = step("l", "HOME", "home-zh")
    displayed(zh, "本机会话", 24, 260, 440)
    en, _ = step("l", "HOME", "home-en")
    displayed(en, "Local session", 24, 260, 440)
    require(original.tobytes() == en.tobytes(), "language round trip failed")
    tasks, line = step("2", "TASKS", "tasks")
    match = re.fullmatch(r"PC TASKS ms=([1-9]\d*) pid=([1-9]\d*) count=([1-9]\d*)", line)
    require(match, "missing task evidence")
    ms, pid, count = map(int, match.groups())
    displayed(tasks, count, 40, 286, 310)
    displayed(tasks, pid, 400, 286, 310)
    displayed(tasks, ms, 40, 391, 310)
    services, line = step("3", "SERVICES", "services")
    match = re.fullmatch(r"PC SERVICES ms=([1-9]\d*) pid=([1-9]\d*) init=1 model=([01])", line)
    require(match and int(match[2]) == pid and int(match[1]) >= ms, "invalid service evidence")
    displayed(services, f"PID {pid}", 406, 249, 316, 26)
    displayed(services, "Visible", 406, 321, 316, 26)
    status = "Found" if match[3] == "1" else "Missing"
    displayed(services, "Local command", 24, 392, 362, 26)
    displayed(services, status, 406, 392, 316, 26)
    for home, caption, value in ((en, "Local command", status),
                                 (zh, "本机命令", "已找到" if match[3] == "1" else "未找到")):
        displayed(home, caption, 503, 34, 150, 18)
        displayed(home, value, 677, 34, 75, 18)
    device, line = step("1", "DEVICE", "device")
    require(parse_sample(line) == vm.sample, "implicit resampling")
    memory(device, vm.sample)
    fresh, line = step("r", "DEVICE", "refresh")
    updated = parse_sample(line)
    refreshed(vm.sample, updated)
    memory(fresh, updated)
    text, line = step("t", "DEVICE", "text", False)
    require(parse_sample(line) == updated, "text fallback changed the sample")
    step("2", "TASKS", "text-tasks", False)
    step("0", "HOME", "text-home", False)
    report = dict(resolution=list(text.size), languages=["en", "zh"], console_pid=pid,
                  tasks=count, model_present=match[3] == "1", previous=vm.sample,
                  refreshed=updated, text_navigation=True, physical="not_run")
    (evidence / "visual.json").write_text(json.dumps(report, indent=2) + "\n", encoding="ascii")
    vm.sample = updated
