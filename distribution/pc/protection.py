"""PC Live, WP-062 • disposable QEMU tests only / 仅限隔离的虚拟机测试。

The only writable disk is generated here. Inspect QEMU counters and compare the
whole file after process exit. Compare firmware variables at the interactive
boundary and after poweroff. Never copy raw firmware, QMP or guest text to JSON.
仅使用临时虚拟内盘。固件首次枚举与系统交互分开记录。证据不含原始固件或设备路径。
"""

import hashlib
import json
from pathlib import Path
import re
import struct
import tempfile
import time
from uuid import UUID

if __package__:
    from . import disk
else:
    import disk


NV_VOLUME = UUID("fff12b8d-7696-4c8b-a985-2747075b4f50").bytes_le
AUTH_STORE = UUID("aaf32c78-947b-439a-a180-2e144ec37792").bytes_le
GLOBAL = UUID("8be4df61-93ca-11d2-aa0d-00e098032b8c").bytes_le
HERE = Path(__file__).resolve().parent
BEGIN = "PC STORAGE BEGIN mounts=0 swap=0 state=tmpfs"
END = "PC STORAGE END mounts=0 swap=0 state=tmpfs"
DEVICE = re.compile(r"PC DEVICE id=([1-9]\d*) ms=([1-9]\d*) total=([1-9]\d*) "
                    r"available=(0|[1-9]\d*)", re.ASCII)
WINDOW = 10  # Seconds of continued firmware observation after disk reads.


def require(condition, message):
    if not condition:
        raise ValueError(message)


def profile():
    # Match build.sh, never infer a weaker test from a missing guest marker.
    # 按构建源文件确定验收条件，不能因访客漏报而降级。
    gui = (HERE / "ui.c").is_file()
    query = (HERE / "query.c").is_file()
    require(gui or not query, "query build requires GUI")
    return ("PC GUI" if gui else "PC TEXT"), query


def boot_variables(blob, *, initial=False):
    """Parse the authenticated variable store in the pinned OVMF 4M format.

    Do not search arbitrary binary data for UTF-16 substrings. A deleted value
    or a nested copy inside an unrelated variable must never serve as evidence.
    只读取有效的 EFI 全局启动变量，忽略删除记录和其他命名空间。
    """
    require(56 <= len(blob) <= 4 * 1024**2 and blob[16:32] == NV_VOLUME
            and blob[40:44] == b"_FVH", "invalid OVMF variable volume")
    volume = struct.unpack_from("<Q", blob, 32)[0]
    start = struct.unpack_from("<H", blob, 48)[0]
    require(56 <= start <= 4096 and start % 8 == 0 and start + 28 <= volume <= len(blob)
            and sum(w[0] for w in struct.iter_unpack("<H", blob[:start])) % 65536 == 0,
            "invalid volume header")
    size, fmt, state = struct.unpack_from("<IBB", blob, start + 16)
    end = start + size
    require(blob[start:start + 16] == AUTH_STORE and (fmt, state) == (0x5a, 0xfe)
            and start + 28 < end <= volume, "invalid OVMF store")
    pos = start + 28
    entries = {}
    while pos < end:
        if blob[pos] == 0xff:
            require(blob[pos:end] == b"\xff" * (end - pos), "partial variable record")
            break
        require(pos + 60 <= end, "truncated variable header")
        magic, status, _, attributes = struct.unpack_from("<HBBI", blob, pos)
        name_len, value_len = struct.unpack_from("<II", blob, pos + 36)
        vendor = blob[pos + 44:pos + 60]
        name_at = pos + 60
        value_at = name_at + name_len
        limit = value_at + value_len
        require(magic == 0x55aa and status in (0x3c, 0x3d, 0x3f)
                and 4 <= name_len <= 4096 and name_len % 2 == 0 and limit <= end
                and blob[value_at - 2:value_at] == b"\0\0", "invalid variable record")
        if vendor == GLOBAL and status == 0x3f:
            name = blob[name_at:value_at - 2].decode("utf-16le")
            require("\0" not in name, "malformed variable name")
            if name in ("BootOrder", "BootNext") or re.fullmatch("Boot[0-9A-Fa-f]{4}", name):
                require(name not in entries and attributes & 1, "duplicate or volatile boot entry")
                entries[name] = (attributes, blob[value_at:limit])
        pos = (limit + 3) & ~3

    raw = entries.get("BootOrder", (0, b""))[1]
    require((raw or initial and "BootOrder" not in entries) and len(raw) % 2 == 0
            and len(raw) <= 512, "missing or malformed BootOrder")
    order = [item[0] for item in struct.iter_unpack("<H", raw)]
    require(len(order) == len(set(order)), "duplicate BootOrder entry")
    for number in order:
        require(len(entries.get(f"Boot{number:04X}", (0, b""))[1]) >= 8,
                "dangling boot option")
    digest = hashlib.sha256()
    for name, (attributes, value) in sorted(entries.items()):
        digest.update(name.encode("ascii") + b"\0" + struct.pack("<II", attributes, len(value)))
        digest.update(value)
    return order, digest.hexdigest()


def device(rows, name):
    require(type(rows) is list and all(type(row) is dict for row in rows), "invalid block reply")
    matches = [row for row in rows if row.get("device") == name]
    require(len(matches) == 1, "missing or ambiguous disk")
    return matches[0]


def snapshot(vm):
    # QEMU uses a writable pflash unit backed by a private OVMF_VARS file.
    # 文件长度应固定，固件自己的变量写入不等于启动项发生改变。
    data = vm.vars.read_bytes()
    require(len(data) == len(vm.initial_vars), "firmware device size changed")
    return boot_variables(data)


def topology(vm, usb):
    drives = vm.qmp("query-block")
    for name, readonly in (("internal", False), ("usb", True)):
        if name == "usb" and not usb:
            require(not any(row.get("device") == name for row in drives), "unexpected USB disk")
            continue
        inserted = device(drives, name).get("inserted")
        require(type(inserted) is dict and inserted.get("ro") is readonly
                and inserted.get("drv") == "raw"
                and inserted.get("file") == str(vm.image if readonly else vm.internal),
                "unexpected disk mode or backing file")


def counters(rows):
    stats = device(rows, "internal").get("stats")
    require(type(stats) is dict, "missing internal disk counters")
    for key in ("wr_operations", "wr_bytes", "unmap_operations", "unmap_bytes",
                "failed_wr_operations", "invalid_wr_operations"):
        require(type(stats.get(key)) is int and stats[key] == 0, "internal disk write or unknown counter")
    for key in ("failed_unmap_operations", "invalid_unmap_operations"):
        if key in stats:
            require(type(stats[key]) is int and stats[key] == 0, "invalid internal discard counter")
    reads = stats.get("rd_operations")
    require(type(reads) is int and reads >= 0, "invalid read counter")
    return reads


def checked_sample(index, ms, total, available):
    require(all(type(v) is int for v in (index, ms, total, available))
            and 0 < ms <= 900_000 and 0 <= available <= total <= 1536 * 1024 and total > 0,
            "invalid device sample")
    return index, ms, total, available


def sample(line):
    match = DEVICE.fullmatch(line)
    require(match and len(line) < 128, "missing device sample")
    return checked_sample(*map(int, match.groups()))


def check_refresh(first, second):
    require(first[0] == 1 and second[0] == 2 and first[1] < second[1]
            and first[2] == second[2], "state or refresh mismatch")


def session(lines):
    mode, query = profile()
    markers = [line for line in lines if line.startswith("PC ")]
    devices = [line for line in markers if line.startswith("PC DEVICE ")]
    require(len(devices) == 3, "missing or duplicate device samples")
    expected = ["PC EFI RAM 65536 uid=1101", BEGIN, "PC READY", mode, "PC HOME"]
    for count, line in enumerate(devices[:2], 1):
        if query:
            expected.append(f"PC READ count={count} source=/proc/meminfo")
        expected.extend([mode, line])
    expected.extend(["PC TEXT", devices[2], "PC STOP", END])
    require(markers == expected, "missing storage, display or shutdown evidence")
    first, second, text = map(sample, devices)
    check_refresh(first, second)
    require(second == text, "text recovery changed the sample")
    return dict(mounted_block_devices=0, swap_devices=0, state="tmpfs",
                first_sample_id=first[0], refreshed_sample_id=second[0],
                text_recovery=True, controlled_shutdown=True)


def cold_boot(vm):
    vm.ready()
    mode, _ = profile()
    require(vm.mode == mode, "unexpected protected display mode")
    topology(vm, True)
    initial, _ = boot_variables(vm.initial_vars, initial=True)
    before, entries = snapshot(vm)
    rows = vm.qmp("query-blockstats")
    reads = counters(rows)
    require(usb_reads(rows) > 0, "unobserved USB source")
    home = vm.shot("protected-home") if mode == "PC TEXT" else None
    for key in ("1", "r"):
        vm.key(key)
        vm.wait("PC DEVICE")
    device_frame = vm.shot("protected-device")
    vm.key("t")
    vm.wait("PC TEXT")
    vm.wait("PC DEVICE")
    text = vm.shot("protected-text")
    # A text-only build redraws the same sample on T. Both device frames must
    # differ from HOME. A graphical build must visibly switch to text on T.
    # 纯文本版按 T 后保留原快照。图形版还须验证切换为文本。
    old = (home if home is not None else device_frame).tobytes()
    for frame in ((device_frame, text) if home is not None else (text,)):
        new = frame.tobytes()
        require(len(old) != len(new) or sum(a != b for a, b in zip(old, new)) > 1024,
                "unchanged device or text fallback frame")
    vm.shutdown()
    require(counters(vm.final_stats) >= reads and usb_reads(vm.final_stats) > 0
            and vm.process.poll() == 0, "lost disk monitor")
    after, current = snapshot(vm)
    require((before, entries) == (after, current), "boot configuration changed during session")
    firmware = dict(initial_order=initial, ready_order=before, shutdown_order=after,
                    ready_entries_sha256=entries, shutdown_entries_sha256=current)
    lines = vm.lines()
    require([line for line in lines if line.startswith("PAOS_SATA_VISIBLE=")] == ["PAOS_SATA_VISIBLE=1"]
            and "PC READY" in lines and lines.index("PAOS_SATA_VISIBLE=1") < lines.index("PC READY"),
            "missing or ambiguous guest SATA evidence")
    return firmware, session(lines)


def usb_reads(rows):
    stats = device(rows, "usb").get("stats")
    require(type(stats) is dict and type(stats.get("rd_operations")) is int
            and type(stats.get("wr_operations")) is int and stats["wr_operations"] == 0,
            "invalid USB counters")
    return stats["rd_operations"]


def no_guest(vm):
    require(not re.search(rb"(?<![A-Za-z0-9])PC [A-Z]", vm.raw_serial()), "unexpected PAOS fallback")


def no_boot(vm, label):
    """Require actual firmware enumeration and a bounded observation, not a timeout pass."""
    topology(vm, vm.image is not None)
    deadline = time.monotonic() + 120
    seen = None
    while time.monotonic() < deadline:
        require(vm.process.poll() is None and vm.qmp("query-status").get("running") is True,
                "firmware negative control exited or paused")
        rows = vm.qmp("query-blockstats")
        probed = counters(rows) > 0 and (vm.image is None or usb_reads(rows) > 0)
        no_guest(vm)
        if probed:
            now = time.monotonic()
            if seen is None:
                seen = now
            if now - seen >= WINDOW:
                snapshot(vm)
                vm.shot(label + "-firmware")
                no_guest(vm)
                counters(vm.qmp("query-blockstats"))
                return "firmware_only"
        time.sleep(.25)
    raise TimeoutError("missing firmware disk probes")


def damaged_image(path):
    # Same protective MBR and GPT as the PC image. The entire ESP is absent.
    # 保留分区表并清空系统分区，不碰原镜像。
    with path.open("xb") as stream:
        stream.truncate(disk.SECTOR * disk.SECTORS)
        for lba, data in disk.metadata():
            stream.seek(lba * disk.SECTOR)
            stream.write(data)


def digest(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1,
            "expected private regular image")
    with path.open("rb") as stream:
        return disk.digest(stream).hex()


def run(image: Path, evidence: Path, VM):
    target = evidence / "protection.json"
    require(not target.exists() and not target.is_symlink(), "expected fresh protection evidence")
    image_hash = digest(image)
    prior = json.loads((evidence / "boot.json").read_bytes())
    samples = prior["samples"]
    require(prior["image_sha256"] == image_hash and prior["shutdown"] == "guest-shutdown"
            and prior.get("display") == profile()[0]
            and type(samples) is list and len(samples) == 3 and all(
                type(row) is dict and row.keys() == {"id", "ms", "total", "available"} for row in samples),
            "missing first boot evidence")
    first, repeated, refreshed = [checked_sample(s["id"], s["ms"], s["total"], s["available"])
                                  for s in samples]
    check_refresh(first, refreshed)
    require(first == repeated, "first boot lost the cached sample")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        internal, damaged = root / "sata.raw", root / "damaged.img"
        with internal.open("xb") as stream:
            for _ in range(16):
                stream.write(b"Z" * 1024**2)
        before = digest(internal)
        with VM(image, evidence, "protected", internal=internal) as vm:
            require(hashlib.sha256(vm.initial_vars).hexdigest() == prior["initial_vars_sha256"],
                    "different firmware baseline")
            firmware, guest = cold_boot(vm)
        after = digest(internal)
        require(after == before, "internal disk changed")
        damaged_image(damaged)
        media = {}
        for label, medium in (("missing", None), ("damaged", damaged)):
            with VM(medium, evidence, label, internal=internal) as vm:
                require(hashlib.sha256(vm.initial_vars).hexdigest() == prior["initial_vars_sha256"],
                        "different firmware baseline")
                media[label] = no_boot(vm, label)
            require(digest(internal) == before, "internal disk changed during fallback")

    require(digest(image) == image_hash, "primary USB image changed")
    report = dict(target="q35-x86_64-tcg", image_sha256=image_hash,
                  internal=dict(before_sha256=before, after_sha256=after,
                                write_requests=0, write_bytes=0, discard_requests=0),
                  firmware=firmware, guest=guest, media=media, observation_seconds=WINDOW,
                  physical_activation="blocked", physical_hardware="not_run")
    with target.open("xb") as out:
        out.write((json.dumps(report, sort_keys=True) + "\n").encode("ascii"))
