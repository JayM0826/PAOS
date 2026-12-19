"""Batch 23 · WP-062 / WP-033A/B. Read-only review of a local CI export.
仅检查本地仿真归档和离线评分样例，始终禁止实机激活。
"""

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True

if __package__:
    from . import disk, protection, target
else:
    import disk
    import protection
    import target


LIMIT = 1024 * 1024
# SHA-256 of 16 MiB of ASCII Z in the disposable SATA fixture.
INTERNAL = "55c7e25571a69216de25162f191bb2847201a09ee7efe46b5bada034acc695d5"
BLOCKED = {"physical_activation": "blocked", "physical_hardware": "not_run"}
AUXILIARY = ("manifest.txt", "drivers.txt", "components.sha256", "inputs.sha256")


def require(ok):
    if not ok:
        raise ValueError("invalid offline evidence")


def digest(value):
    require(type(value) is str and re.fullmatch("[0-9a-f]{64}", value))
    return value


def same(actual, expected):
    """JSON equality including integer types / 区分布尔值、整数和浮点数。"""
    require(json.dumps(actual, sort_keys=True, allow_nan=False)
            == json.dumps(expected, sort_keys=True, allow_nan=False))


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs))
    return result


def load(data):
    return json.loads(data.decode("utf-8"), object_pairs_hook=unique)


@contextmanager
def regular(path, limit=LIMIT):
    # Only fixed filenames below a trusted, stationary, extracted directory.
    # 只读稳定目录下的固定文件名，不跟随链接，不打开设备。
    require(not path.drive.startswith("\\\\") and ".." not in path.parts)
    for part in [*reversed(path.parents), path]:
        info = part.lstat()
        require(not getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))
        if part != path:
            require(stat.S_ISDIR(info.st_mode))
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 < info.st_size <= limit)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags | getattr(os, "O_BINARY", 0)), "rb") as stream:
        require(os.path.samestat(info, os.fstat(stream.fileno())))
        yield stream
        after = os.fstat(stream.fileno())
        require((info.st_mtime_ns, info.st_size) == (after.st_mtime_ns, after.st_size))


def checksums(data):
    entries = {}
    for line in data.decode("ascii").splitlines():
        value, sep, name = line.partition("  ")
        require(sep and name and name not in entries)
        entries[name] = digest(value)
    return entries


class Archive:
    """Checksum labels are never used as paths / 不从清单提取访问路径。"""

    def __init__(self, root):
        self.root = root
        with regular(root / "SHA256SUMS") as f:
            self.hashes = checksums(f.read(LIMIT + 1))

    def read(self, name, limit=LIMIT):
        with regular(self.root / name, limit) as f:
            data = f.read(limit + 1)
        require(len(data) <= limit and self.hashes.get("./" + name) == hashlib.sha256(data).hexdigest())
        return data

    def image(self, name, expected):
        require(self.hashes.get("./" + name) == expected)
        with regular(self.root / name, disk.SECTORS * disk.SECTOR) as stream:
            disk.verify_gpt(stream)
            stream.seek(0)
            require(hashlib.file_digest(stream, "sha256").hexdigest() == expected)


def check_build(files, image, sha, commit):
    require(re.fullmatch("[a-f0-9]{40}", commit))
    require(digest(sha) == files.hashes.get("./" + image))
    require(files.read("result.txt") == b"exit_code=0\nphysical_hardware=not_run\n")
    source = files.read("source.txt").decode("utf-8").splitlines()
    require(len(source) >= 2 and source[0] == "commit=" + commit)
    epoch = source[1].removeprefix("source_date_epoch=")
    require(source[1] == "source_date_epoch=" + epoch and re.fullmatch("[0-9]{9,10}", epoch))
    stages = ("first", "second")
    same(checksums(files.read("rebuild.sha256")), {f"{s}/{image}": sha for s in stages})
    sums = checksums(files.read("first/image.sha256"))
    require(set(sums) == {*AUXILIARY, image, *("esp/" + name for name in disk.FILES)})
    require(sums[image] == sha)
    same(checksums(files.read("second/image.sha256")), sums)
    for stage in stages:
        for name in AUXILIARY:
            require(hashlib.sha256(files.read(stage + "/" + name)).hexdigest() == sums[name])
    manifest = files.read("first/manifest.txt").decode("ascii").splitlines()
    require(len(manifest) == 3 and re.fullmatch(r"kernel=[\w.+-]+-amd64", manifest[0])
            and manifest[1] == "epoch=" + epoch and manifest[2].startswith("drivers="))
    drivers = set(manifest[2].removeprefix("drivers=").split())
    require({"xhci_pci", "hid_generic", "usbhid", "sd_mod", "usb_storage", "bochs", "ahci"} <= drivers)
    components = checksums(files.read("first/components.sha256"))
    require({"./bin/guest", "./bin/paos", "./init", "./busybox", "./load"} <= components.keys())
    inputs = checksums(files.read("first/inputs.sha256"))
    require(inputs.get("paos") == components["./bin/paos"]
            and inputs.get("busybox") == components["./busybox"]
            and inputs.get("distribution/pc/init.sh") == components["./init"]
            and inputs.get("vmlinuz-" + manifest[0][7:]) == sums["esp/boot/vmlinuz"])
    installed = set()
    for driver in files.read("first/drivers.txt").decode("ascii").splitlines():
        if re.fullmatch(r"builtin [\w-]+", driver):
            installed.add(driver[8:].replace("-", "_"))
            continue
        require(driver in inputs)
        module = re.fullmatch(r"([\w+-]+)\.ko(?:\.(?:xz|gz|zst))?", driver.split("/")[-1])
        require(module and "./drivers/" + module[1] + ".ko" in components)
        installed.add(module[1].replace("-", "_"))
    require(drivers <= installed)
    smoke = checksums(files.read("smoke/boot-inputs.sha256"))
    require(smoke.get("/inputs/paos") == inputs["paos"]
            and smoke.get("/boot/vmlinuz-" + manifest[0][7:]) == sums["esp/boot/vmlinuz"])
    return sums, smoke


def check_protection(data, sha):
    firmware = data["firmware"]
    initial, ready = firmware["initial_order"], firmware["ready_order"]
    for order in initial, ready:
        require(type(order) is list and len(order) <= 256
                and all(type(v) is int and 0 <= v <= 65535 for v in order)
                and len(set(order)) == len(order))
    require(ready)
    entries = digest(firmware["ready_entries_sha256"])
    same(data, dict(
        target="q35-x86_64-tcg", image_sha256=sha,
        internal=dict(before_sha256=INTERNAL, after_sha256=INTERNAL,
                      write_requests=0, write_bytes=0, discard_requests=0),
        firmware=dict(initial_order=initial, ready_order=ready, shutdown_order=ready,
                      ready_entries_sha256=entries, shutdown_entries_sha256=entries),
        # T must leave a usable text terminal even on a text-only build.
        # text_recovery 表示按 T 后文本终端可用，不代表已经验证图形界面。
        guest=dict(mounted_block_devices=0, swap_devices=0, state="tmpfs", first_sample_id=1,
                   refreshed_sample_id=2, text_recovery=True, controlled_shutdown=True),
        media=dict(missing="firmware_only", damaged="firmware_only"), observation_seconds=10, **BLOCKED))


def check_rescue(data, sums):
    archive = digest(data["initrd_sha256"])
    require(archive not in sums.values())
    same(data, dict(target="q35-x86_64-tcg", boot="direct-kernel-busybox-initramfs",
                    kernel_sha256=sums["esp/boot/vmlinuz"], initrd_sha256=archive,
                    attached_disks=0, marker="PC RESCUE x86_64 RAM OK", exit_code=0, **BLOCKED))


def check_console(log, data):
    """Replay the fixed navigation sequence from the corresponding trusted checkout."""
    here = Path(__file__).resolve().parent
    gui, query = (here / "ui.c").is_file(), (here / "query.c").is_file()
    mode = "PC GUI" if gui else "PC TEXT"
    require((gui or not query) and data["display"] == mode)
    # Later visual and query probes may add events between navigation and shutdown.
    # 后续图形及查询检查可追加记录，但全程只允许一次启动和一次正常关机。
    efi = "PC EFI RAM 65536 uid=1101"
    boundaries = ("PC EFI", "PC STORAGE", "PC READY", "PC STOP")
    require(all(line.startswith("PC ") and not line.startswith(
        ("PC STALE", "PC GUEST RETRY", "PC INIT FAILED")) for line in log))
    require([s for s in log if s.startswith(boundaries)] ==
            [efi, protection.BEGIN, "PC READY", "PC STOP", protection.END])
    require(log[-2:] == ["PC STOP", protection.END])

    first, repeat, refresh = [
        "PC DEVICE id={id} ms={ms} total={total} available={available}".format(**row)
        for row in data["samples"]]
    expected = [efi, protection.BEGIN, "PC READY", mode, "PC HOME"]
    if query:
        expected.append("PC READ count=1 source=/proc/meminfo")
    expected.extend([mode, first])
    for page, fields in (("TASKS", "count=[0-9]+"), ("SERVICES", "init=[01] model=[01]")):
        expected.append(mode)
        name = "PC " + page
        if gui:
            require(len(log) > len(expected))
            name = log[len(expected)]
            require(re.fullmatch("PC " + page + " ms=[0-9]+ pid=[0-9]+ " + fields, name))
        expected.append(name)
    expected.extend([mode, repeat])
    if query:
        expected.append("PC READ count=2 source=/proc/meminfo")
    expected.extend([mode, refresh, mode, "PC HOME"])
    require(log[:len(expected)] == expected)


def check_boot(files, sha, smoke):
    data = load(files.read("evidence/boot.json"))
    require(data.keys() == {"usb_bytes_read", "firmware_sha256", "initial_vars_sha256",
                            "image_sha256", "display", "shutdown", "samples", "physical"})
    require(digest(data["firmware_sha256"]) != digest(data["initial_vars_sha256"]))
    require(data["firmware_sha256"] == smoke["/usr/share/OVMF/OVMF_CODE_4M.fd"]
            and data["initial_vars_sha256"] == smoke["/usr/share/OVMF/OVMF_VARS_4M.fd"])
    require(type(data["usb_bytes_read"]) is int and data["usb_bytes_read"] > 0
            and data["image_sha256"] == sha and data["display"] in ("PC TEXT", "PC GUI")
            and data["physical"] == "not_run" and data["shutdown"] == "guest-shutdown")
    first, repeat, refresh = data["samples"]
    for row in first, repeat, refresh:
        require(row.keys() == {"id", "ms", "total", "available"}
                and all(type(v) is int and 0 <= v < 2**64 for v in row.values())
                and 0 < row["ms"] <= 900_000 and 0 < row["total"] <= 1536 * 1024
                and row["available"] <= row["total"])
    require(first == repeat and first["id"] == 1 and refresh["id"] == 2
            and first["total"] == refresh["total"] and first["ms"] < refresh["ms"])
    log = files.read("evidence/main-serial.log").decode("ascii").splitlines()
    check_console(log, data)
    for page in ("home", "device", "tasks", "services", "return", "refresh", "back"):
        png = files.read("evidence/" + page + ".png", 16 * LIMIT)
        require(png.startswith(b"\x89PNG\r\n\x1a\n") and png.endswith(b"IEND\xaeB\x60\x82"))
    return data["display"]


def rating_fixture():
    """Fixed offline vectors only / 固定离线样例，不代替实测模型证据。"""
    from importlib.util import module_from_spec, spec_from_file_location

    source = Path(__file__).resolve().parents[1] / "qemu" / "rating_replay.py"
    spec = spec_from_file_location("rating_replay", source)
    ratings = module_from_spec(spec)
    spec.loader.exec_module(ratings)
    rows = []
    for profile, hits in (("compact", 3), ("context", 4)):
        for i, (text, _) in enumerate(ratings.STATUS_V1):
            label = ("system", "service", "task")[i % 3] if i < hits else "unknown"
            rows.append(dict(profile=profile, text=text, label=label))
    for operation, budget, compact, winner in (
            ("standard", 8192, True, "compact"), ("standard", 8192, False, "context"),
            ("precise", 8192, True, "context"), ("standard", 1024, True, None)):
        decision = ratings.replay(rows, operation, budget, dict(compact=compact, context=True))
        same([decision[k] for k in ("standard", "compact_score", "context_score",
                                     "selected", "reason", "dispatches", "charge")],
             ["status-v1", 50, 66, winner, "ELIGIBLE" if winner else "NO_MATCH", 0, 0])


def review(root, commit, sha):
    profile = target.load_profile()
    gaps = target.evaluate({})["gaps"] + ["media_readback", "owner_authorization",
                                       "shared_firmware_and_power", "physical_cold_boot"]
    result = dict(target.BLOCKED, mode="offline-review", target=profile["id"],
                  revision=profile["revision"], missing_physical=gaps,
                  model_measurement="not_run", rating_replay="not_run", packet="incomplete")
    if root is None:
        require(commit is None and sha is None)
        return result
    require(commit and sha)
    files = Archive(root)
    image = profile["image"]["name"]
    sums, smoke = check_build(files, image, sha, commit)
    display = check_boot(files, sha, smoke)
    protected = load(files.read("evidence/protection.json"))
    check_protection(protected, sha)
    same(protection.session(files.read("evidence/protected-serial.log").decode("ascii").splitlines()),
         protected["guest"])
    check_rescue(load(files.read("evidence/rescue.json")), sums)
    files.image(image, sha)
    rating_fixture()
    return dict(result, packet="emulation_records_matched", rating_replay="offline_fixture_only",
                display=display, commit=commit, image_sha256=sha)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError("invalid arguments")


def main():
    parser = Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("archive", type=Path, nargs="?")
    parser.add_argument("--commit")
    parser.add_argument("--image-sha256")
    try:
        args = parser.parse_args()
        packet = review(args.archive, args.commit, args.image_sha256)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError, ImportError):
        packet = dict(target.BLOCKED, packet="rejected")
    print(json.dumps(packet, sort_keys=True))
    return 0 if packet["packet"] == "emulation_records_matched" else 1


if __name__ == "__main__":
    raise SystemExit(main())
