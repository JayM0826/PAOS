"""PC Live guest confirmation / 同次启动内核对查询与手动页面。"""
import hashlib
import json
import re


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def sample(line, page):
    match = re.fullmatch(
        rf"PC {page} id=([1-9][0-9]{{0,19}}) ms=([1-9][0-9]{{0,19}}) "
        r"total=([1-9][0-9]{0,19}) available=(0|[1-9][0-9]{0,19})", line)
    require(match, "invalid memory result")
    values = dict(zip(("id", "ms", "total", "available"), map(int, match.groups())))
    require(max(values.values()) < 2**64 and values["available"] <= values["total"],
            "memory result out of range")
    return values


def newer(previous, current):
    require(current["id"] == previous["id"] + 1 and current["ms"] > previous["ms"] and
            current["total"] == previous["total"], "guest refresh missing, repeated or inconsistent")


def read_mark(count):
    return f"PC READ count={count} source=/proc/meminfo"


def receipt(request, status, grants, reason):
    return (f"PC RECEIPT id={request} status={status} dispatch={request} "
            f"grants={grants} charges={request} reason={reason}")


def dialogue(vm):
    """Check every PC event in order. Prefix searches could hide a premature read."""
    prior = vm.sample
    count = prior["id"]
    lines = vm.lines()
    require(count == 2 and [s for s in lines if s.startswith("PC READ ")] ==
            [read_mark(1), read_mark(2)] and not any(s.startswith("PC RECEIPT") for s in lines),
            "unexpected initial read or dispatch history")
    frames = {}
    receipts = []

    def step(key, *expected):
        vm.key(key)
        for marker in expected:
            require(vm.wait("PC ") == marker, "unexpected PC event, expected " + marker)
            if marker.startswith("PC RECEIPT "):
                receipts.append(marker)

    step("a", receipt(1, "suggest", 0, "system"), "PC SUGGEST", "PC GUI", "PC CONFIRM")
    frames["first"] = vm.shot("query-first")
    step("n", receipt(1, "cancel", 0, "operator"), "PC CANCEL", "PC GUI", "PC HOME")
    frames["cancel"] = vm.shot("query-cancel")
    step("a", receipt(2, "suggest", 0, "system"), "PC SUGGEST", "PC GUI", "PC CONFIRM")
    frames["confirm"] = vm.shot("query-confirm")
    step("y", receipt(2, "allow", 1, "confirmed"), read_mark(count+1), "PC GUI")
    result = sample(vm.wait("PC "), "RESULT")
    newer(prior, result)
    frames["result"] = vm.shot("query-result")
    step("1", "PC GUI")
    manual = sample(vm.wait("PC "), "DEVICE")
    require(result == manual, "manual page did not reuse the confirmed snapshot")
    frames["manual"] = vm.shot("query-manual")
    step("r", read_mark(count+2), "PC GUI")
    fresh = sample(vm.wait("PC "), "DEVICE")
    newer(manual, fresh)
    frames["refresh"] = vm.shot("query-refresh")
    step("0", "PC GUI", "PC HOME")
    record = dict(source="/proc/meminfo", units="KiB", clock="guest uptime ms",
                  previous=prior, result=result, manual=manual, refresh=fresh, receipts=receipts,
                  dispatches=2, grants=1, charges=2, confirmed_reads=1, refresh_reads=1)
    return record, frames


def check_frames(frames, crop):
    """Compare the four displayed fields, ignoring surrounding titles / 四个数值区逐像素复核。"""
    from PIL import ImageChops
    require(len({image.size for image in frames.values()}) == 1, "display mode changed")
    for a, b in (("first", "cancel"), ("cancel", "confirm"), ("confirm", "result"),
                 ("result", "manual")):
        diff = ImageChops.difference(frames[a], frames[b]).convert("L")
        require(sum(diff.histogram()[16:]) > 256, "missing query screen transition")
    hashes = {}
    for key in ("first", "confirm", "result", "manual", "refresh"):
        area = crop(frames[key]).convert("RGB")
        require(max(area.convert("L").histogram()) < area.width * area.height - 256,
                "missing memory fields")
        hashes[key] = hashlib.sha256(area.tobytes()).hexdigest()
    require(hashes["first"] == hashes["confirm"] and hashes["confirm"] != hashes["result"]
            and hashes["result"] == hashes["manual"] and hashes["manual"] != hashes["refresh"],
            "snapshot pixels changed on reuse or failed to refresh")
    return hashes


def run(vm, evidence):
    from visual import displayed, memory, memory_crop
    record, frames = dialogue(vm)
    # The confirmation can show only the existing manual snapshot. Compare
    # glyphs as well as pixel hashes, so two equally wrong screens fail.
    for key, field, title in (("first", "previous", "Show memory usage?"),
                              ("confirm", "previous", "Show memory usage?"),
                              ("result", "result", "Memory result"),
                              ("manual", "manual", "Memory"),
                              ("refresh", "refresh", "Memory")):
        displayed(frames[key], title, 24, 190, 480, 26)
        displayed(frames[key], "/proc/meminfo", 515, 188, 213, 18)
        memory(frames[key], record[field])
    record["memory_pixels_sha256"] = check_frames(frames, memory_crop)
    with (evidence / "question.json").open("x", encoding="ascii") as out:
        json.dump(record, out, indent=2)
        out.write("\n")
    vm.sample = record["refresh"]
