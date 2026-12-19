"""Build a removable UEFI image in a fresh file. / 仅在新文件中构建可移动 UEFI 镜像。"""

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import stat
import struct
import subprocess
import tempfile
from uuid import UUID
from zlib import crc32


SECTOR = 512
SECTORS = 192 * 1024**2 // SECTOR
START = 2048
END = SECTORS - 2048  # exclusive, leave space for secondary GPT
FAT_BYTES = (END - START) * SECTOR
DISK_ID = UUID("84bd9cd7-4207-4db6-a2b7-f51b82eac460")
ESP_ID = UUID("beab7c24-a845-46f6-a901-0a8ad432d412")
ESP_TYPE = UUID("c12a7328-f81f-11d2-ba4b-00a0c93ec93b")
SERIAL = 0x50414F53
DIRS = ("EFI", "EFI/BOOT", "boot")
FILES = ("EFI/BOOT/BOOTX64.EFI", "EFI/BOOT/grub.cfg", "boot/vmlinuz", "boot/initrd.gz")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def metadata():
    """Protective MBR without boot code, mirrored GPT. / 无引导代码的保护 MBR 和双份 GPT。"""
    mbr = bytearray(SECTOR)
    struct.pack_into("<B3sB3sII", mbr, 446, 0, b"\0\2\0", 0xee, b"\xff"*3, 1, SECTORS - 1)
    mbr[510:] = b"\x55\xaa"
    yield 0, mbr
    entries = bytearray(128 * 128)
    struct.pack_into("<16s16sQQQ72s", entries, 0, ESP_TYPE.bytes_le, ESP_ID.bytes_le,
                     START, END - 1, 0, "PAOS ESP".encode("utf-16le"))
    last = SECTORS - 1
    for here, other, table in ((1, last, 2), (last, 1, last - 32)):
        header = bytearray(SECTOR)
        struct.pack_into("<8sIIIIQQQQ16sQIII", header, 0, b"EFI PART", 0x10000, 92,
                         0, 0, here, other, 34, last - 33, DISK_ID.bytes_le,
                         table, 128, 128, crc32(entries))
        struct.pack_into("<I", header, 16, crc32(header[:92]))
        yield here, header
        yield table, entries


def verify_gpt(image):
    require(image.seek(0, 2) == SECTORS * SECTOR, "wrong disk size")
    # Compare every field including both CRCs against the fixed layout.
    for lba, expected in metadata():
        image.seek(lba * SECTOR)
        require(image.read(len(expected)) == expected, "invalid GPT or protective MBR")


def normalize(volume):
    """Walk directory chains only. / 仅遍历目录簇链，保留文件内容和长文件名。"""
    require(volume.seek(0, 2) == FAT_BYTES, "wrong ESP size")
    volume.seek(0)
    boot = volume.read(SECTOR)
    require(boot[510:] == b"\x55\xaa" and boot[82:90] == b"FAT32   "
            and struct.unpack_from("<HBHBHH", boot, 11) == (512, 1, 32, 2, 0, 0)
            and boot[22:24] == bytes(2)
            and struct.unpack_from("<II", boot, 28) == (START, END - START)
            and struct.unpack_from("<I", boot, 67)[0] == SERIAL, "invalid FAT32 BPB")
    size = struct.unpack_from("<I", boot, 36)[0]
    root = struct.unpack_from("<I", boot, 44)[0]
    data = 32 + 2 * size
    limit = END - START - data + 2
    require(65527 <= limit <= size * 128 and root == 2, "invalid FAT geometry")
    volume.seek(32 * SECTOR)
    fat = volume.read(size * SECTOR)
    require(volume.read(len(fat)) == fat, "FAT copies differ")
    pending = [root]
    seen = set()
    # 2000-01-01 midnight, including creation tenths, access and modification.
    date = (20 << 9) | 33
    while pending:
        cluster = pending.pop()
        while True:
            require(2 <= cluster < limit and cluster not in seen, "bad directory chain")
            seen.add(cluster)
            offset = (data + cluster - 2) * SECTOR
            volume.seek(offset)
            block = bytearray(volume.read(SECTOR))
            for pos in range(0, SECTOR, 32):
                if block[pos] == 0:
                    break
                if block[pos] == 0xe5 or block[pos + 11] == 15:
                    continue
                struct.pack_into("<BHHH", block, pos + 13, 0, 0, date, date)
                struct.pack_into("<HH", block, pos + 22, 0, date)
                if block[pos + 11] & 16 and block[pos] != ord("."):
                    high = struct.unpack_from("<H", block, pos + 20)[0]
                    low = struct.unpack_from("<H", block, pos + 26)[0]
                    pending.append(high << 16 | low)
            volume.seek(offset)
            volume.write(block)
            cluster = struct.unpack_from("<I", fat, cluster * 4)[0] & 0x0fffffff
            if cluster >= 0x0ffffff8:
                break


def check_directory(path):
    for parent in (*reversed(path.parents), path):
        info = parent.lstat()
        require(stat.S_ISDIR(info.st_mode) and not getattr(info, "st_reparse_tag", 0),
                "expected ordinary directory")


def inventory(source):
    check_directory(source)
    for folder in ("", *DIRS):
        directory = source / folder
        check_directory(directory)
        expected = {Path(p).name for p in DIRS + FILES if Path(p).parent == Path(folder)}
        require(set(os.listdir(directory)) == expected, "unexpected ESP layout")
    total = 0
    for name in FILES:
        info = (source / name).lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                and not getattr(info, "st_reparse_tag", 0) and info.st_size > 0,
                "expected nonempty private file")
        total += info.st_size
    require(total < FAT_BYTES, "payload too large")


def digest(stream):
    stream.seek(0)
    result = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024**2), b""):
        result.update(chunk)
    return result.digest()


def populate(source, work):
    # Private scratch names keep user paths out of mtools drive/option syntax.
    def run(*args, **kwargs):
        subprocess.run(args, cwd=work, check=True, timeout=120,
                       env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C",
                            "TZ": "UTC", "HOME": str(work)}, **kwargs)

    path = work / "esp.img"
    with path.open("xb") as volume:
        volume.truncate(FAT_BYTES)
    run("mkfs.fat", "--invariant", "-F", "32", "-g", "64/32", "-s", "1", "-R", "32",
        "-h", str(START), "-i", f"{SERIAL:08x}", path.name)
    for folder in DIRS:
        run("mmd", "-i", path.name, "::/" + folder)
    hashes = {}
    for name in FILES:
        with (source / name).open("rb") as payload, (work / "input").open("xb") as staged:
            hashes[name] = digest(payload)
            payload.seek(0)
            shutil.copyfileobj(payload, staged)
        run("mcopy", "-i", path.name, "input", "::/" + name)
        (work / "input").unlink()
    with path.open("r+b") as volume:
        normalize(volume)
    run("fsck.fat", "-n", path.name)
    for name in FILES:
        with tempfile.TemporaryFile(dir=work) as copy:
            run("mcopy", "-i", path.name, "::/" + name, "-", stdout=copy)
            require(digest(copy) == hashes[name], "ESP readback mismatch")
    return path


def build(source, destination):
    source, destination = Path(source).absolute(), Path(destination).absolute()
    inventory(source)
    check_directory(destination.parent)
    if os.path.lexists(destination):
        raise FileExistsError("output already exists")
    require(source.resolve() not in (destination.parent.resolve() / destination.name).parents,
            "output inside ESP")
    with tempfile.TemporaryDirectory() as scratch:
        volume = populate(source, Path(scratch))
        with destination.open("x+b") as image:
            try:
                image.truncate(SECTORS * SECTOR)
                for lba, block in metadata():
                    image.seek(lba * SECTOR)
                    image.write(block)
                image.seek(START * SECTOR)
                with volume.open("rb") as payload:
                    shutil.copyfileobj(payload, image)
                require(image.tell() == END * SECTOR, "wrong partition length")
                verify_gpt(image)
            except BaseException:
                image.close()
                destination.unlink()
                raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("esp", type=Path)
    parser.add_argument("image", type=Path)
    args = parser.parse_args()
    build(args.esp, args.image)
