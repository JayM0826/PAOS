"""Bind a resolved lab plan to local build outputs. No signing or execution.
将已解析的实验计划与本地产物绑定，不签名、不执行产物。
"""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct

from distribution.constellation import inventory
from distribution.indicator import link
from distribution.pc import disk


MANIFEST = "build.json"
FIRMWARE = "indicator.elf"
PC_IMAGE = "paos-live-x86_64.img"
OUTPUTS = {
    ("qemu-x86_64", "collector"): ("vmlinuz", "edge.gz"),
    ("qemu-x86_64", "desktop"): ("vmlinuz", "desktop.gz"),
    ("qemu-x86_64", "server"): ("vmlinuz", "server.gz"),
    ("mps2-an385", "indicator"): (FIRMWARE,),
    ("x86_64-pc", "desktop"): (PC_IMAGE,),
}
LABELS = {"profile", "target", "role", "ui", "kernel", "conformance"}
LISTS = {"components", "drivers", "required_behaviors"}


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _outputs(revision, plan):
    _require(type(revision) is str and re.fullmatch("[0-9a-f]{40}", revision),
             "expected full source revision")
    # The dispatcher resolves the policy independently. Never infer it from build.json.
    # 调用方独立解析策略，不通过清单反推预期计划。
    _require(type(plan) is dict and plan.keys() == LABELS | LISTS
             and all(type(plan[k]) is str and plan[k] for k in LABELS)
             and plan["conformance"] == "unverified", "invalid build plan")
    for key in LISTS:
        values = plan[key]
        _require(type(values) is list and values and all(type(v) is str and v for v in values)
                 and len(set(values)) == len(values), "invalid plan list")
    names = OUTPUTS.get((plan["target"], plan["role"]))
    _require(names, "unsupported build output")
    return names


def _directory(root, names):
    _require(root.is_absolute() and not root.drive.startswith("\\\\") and ".." not in root.parts,
             "expected absolute local output directory")
    disk.check_directory(root)
    remaining = set(names)
    with os.scandir(root) as entries:
        for entry in entries:
            _require(entry.name in remaining, "unexpected build output")
            remaining.remove(entry.name)
            # Windows DirEntry.stat() omits link counts. / Windows 须另查链接数。
            info = (root / entry.name).lstat()
            _require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                     and not getattr(info, "st_file_attributes", 0) & 0x400,
                     "expected private regular file")
    _require(not remaining, "missing build output")


def _firmware(path, diagnostics):
    """Check the lab's ARM ELF32 vectors and load segments. / 检查固件向量与加载段。"""
    try:
        data = link.firmware(path)
    except link.Failure as error:
        raise ValueError(str(error)) from None
    entry, table, sections = struct.unpack_from("<III", data, 24)
    header, stride, count = struct.unpack_from("<HHH", data, 40)
    # EABI5, Thumb reset handler beyond the 48 vectors in layout.ld.
    # EABI5，Thumb 复位入口须位于链接脚本要求的 48 项向量表之后。
    _require(entry & 1 and entry >= 192 and data[39] == 5
             and header == 52 and stride == 32 and 1 <= count <= 32
             and 52 <= table <= len(data) - count * stride, "invalid Thumb entry or program headers")
    width, total, strings = struct.unpack_from("<HHH", data, 46)
    if sections or total or strings:
        _require(width == 40 and strings < total and 52 <= sections <= len(data) - total * width,
                 "invalid section table")
    vectors = executable = marker = False
    ranges = []
    for offset in range(table, table + count * stride, stride):
        kind, start, address, physical, size, memory, flags, align = struct.unpack_from("<8I", data, offset)
        _require(kind not in (2, 3), "unexpected dynamic loader")
        if kind != 1:
            continue
        _require(address == physical and address + memory <= 0x10000 and flags in (4, 5)
                 and 0 < size == memory and start + size <= len(data), "invalid firmware segment")
        _require(align <= 1 or (not align & (align - 1) and (start - address) % align == 0),
                 "invalid segment alignment")
        _require(all(address + size <= low or high <= address for low, high in ranges),
                 "overlapping firmware segments")
        ranges.append((address, address + size))
        segment = data[start:start + size]
        if address == 0:
            _require(size >= 192 and segment.startswith(struct.pack("<II", 0x20004000, entry)),
                     "invalid MPS2 reset vectors")
            vectors = True
        if flags & 1 and address <= entry - 1 and entry < address + size:
            executable = True
        marker |= b"INFO PAOS-MICRO 1" in segment
    _require(vectors and executable, "missing reset vectors or executable entry")
    _require(marker == diagnostics and (b"INFO PAOS-MICRO 1" in data) == diagnostics,
             "firmware diagnostics mismatch")
    return data


def _disk_hash(image):
    """Stream the 192 MiB PC image. / 流式读取固定大小的 PC 镜像。"""
    disk.verify_gpt(image)
    image.seek(disk.START * disk.SECTOR)
    boot = image.read(disk.SECTOR)
    _require(boot[510:] == b"\x55\xaa" and boot[82:90] == b"FAT32   "
             and struct.unpack_from("<HBHBHH", boot, 11) == (512, 1, 32, 2, 0, 0)
             and boot[22:24] == bytes(2)
             and struct.unpack_from("<II", boot, 28) == (disk.START, disk.END - disk.START)
             and boot[67:71] == struct.pack("<I", disk.SERIAL), "unexpected ESP header")
    # Mirror disk.normalize's geometry without writing to the image.
    # 按 disk.normalize 的几何参数检查，全程只读。
    size, = struct.unpack_from("<I", boot, 36)
    root, = struct.unpack_from("<I", boot, 44)
    limit = disk.END - disk.START - 32 - 2 * size + 2
    _require(root == 2 and size <= 4096 and 65527 <= limit <= size * 128, "invalid FAT geometry")
    image.seek((disk.START + 32) * disk.SECTOR)
    fat = image.read(size * disk.SECTOR)
    _require(image.read(len(fat)) == fat, "FAT copies differ")
    directory = image.read(disk.SECTOR)
    clusters = {root}
    for offset, name in ((0, b"EFI        "), (32, b"BOOT       ")):
        _require(directory[offset:offset + 12] == name + b"\x10", "missing ESP directory")
        high, low = struct.unpack_from("<H4xH", directory, offset + 20)
        cluster = high << 16 | low
        _require(2 < cluster < limit and cluster not in clusters, "invalid ESP directory cluster")
        clusters.add(cluster)
    for cluster in clusters:
        end, = struct.unpack_from("<I", fat, cluster * 4)
        _require(end & 0x0fffffff >= 0x0ffffff8, "invalid directory chain")
    return {"size": disk.SECTORS * disk.SECTOR, "sha256": disk.digest(image).hex()}


def _describe(path, plan):
    if path.name == PC_IMAGE:
        with path.open("rb") as image:
            return _disk_hash(image)
    if path.name == FIRMWARE:
        data = _firmware(path, "diagnostics" in plan["components"])
    else:
        data = inventory.regular(path)
        if path.name == "vmlinuz":
            inventory.kernel(data)
        else:
            init = inventory.regular(inventory.HERE / "init.sh", 64 << 10)
            inventory.inventory(path.stem, inventory.archive(data), init)
    return {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def _expected(root, revision, plan, *, checking):
    names = _outputs(revision, plan)
    _directory(root, (*names, MANIFEST) if checking else names)
    files = {name: _describe(root / name, plan) for name in names}
    result = {"schema": "paos.forge.build.v1", "revision": revision,
              "plan": deepcopy(plan), "files": files}
    data = (json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")
    _require(len(data) <= 65536, "build record too large")
    return result, data


def write(root: Path, revision: str, plan: dict) -> dict:
    """Create the record once, after inspection. / 核验后首次写入，不覆盖旧清单。"""
    result, data = _expected(root, revision, plan, checking=False)
    with (root / MANIFEST).open("xb") as stream:
        stream.write(data)
    return result


def verify(root: Path, revision: str, plan: dict) -> dict:
    """Compare canonical bytes, rejecting even duplicate keys. / 逐字节比较，拒绝重复键。"""
    result, expected = _expected(root, revision, plan, checking=True)
    with (root / MANIFEST).open("rb") as stream:
        _require(stream.read(len(expected) + 1) == expected, "build record mismatch")
    return result
