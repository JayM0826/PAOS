"""Assemble a Pi 3B candidate file and check the extracted guest. No device I/O.
仅构建树莓派 3B 候选文件并验证从中取出的来宾。不访问实物设备。
"""

import argparse
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

from distribution.constellation.machines import Failure, MIB, local, read, require, sha
from hardware.armboard import check


VENDOR = {"bootcode.bin": (16 << 10, MIB), "fixup.dat": (1024, MIB),
          "start.elf": (MIB, 16 * MIB)}
BOOT = {Path(k).name: limit for k, limit in check.FILES.items() if k.startswith("boot/")}
LINES = ("PAOS BOARD pi3b ttyAMA0", "PAOS MMC seen", "PAOS PROBE DONE")
SECTOR, START, SIZE = 512, 2048, 64 * MIB
OFFSET = START * SECTOR
DISK = f"candidate@@{OFFSET}"


def capture(path, pin):
    """Validate an offline three-line excerpt only. / 仅验证离线三行摘录。"""
    raw = read(path.absolute(), 256)
    require(sha(raw) == pin, "serial digest mismatch")
    require(any(raw == nl.join(line.encode() for line in LINES) + nl
                for nl in (b"\n", b"\r\n")), "unexpected serial excerpt")
    return dict(serial_sha256=pin, transcript="expected_lines_only", source_verified=False)


def vendor_files(folder, pin):
    local(folder, directory=True)
    require(set(os.listdir(folder)) == {*VENDOR, "SHA256SUMS"}, "incomplete vendor set")
    record = read(folder / "SHA256SUMS", 512)
    require(sha(record) == pin, "unapproved vendor manifest")
    files = {}
    for name, (low, high) in VENDOR.items():
        data = read(folder / name, high)
        require(len(data) >= low, "short vendor file")
        files[name] = data
    expected = "".join(f"{sha(data)}  {name}\n" for name, data in files.items()).encode()
    require(record == expected, "vendor digest mismatch")
    return files


def mbr():
    block = bytearray(SECTOR)
    # CHS 64 heads, 32 sectors. One LBA FAT32 partition, no executable boot code.
    # 单一 FAT32 LBA 分区，无引导代码，CHS 几何为 64 磁头、32 扇区。
    struct.pack_into("<B3sB3sII", block, 446, 0, bytes((0, 1, 1)), 12,
                     bytes((63, 32, 63)), START, SIZE // SECTOR - START)
    block[510:] = b"\x55\xaa"
    return bytes(block)


def tool(work, *args):
    return subprocess.run(args, check=True, cwd=work, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60,
                          env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C",
                               "TZ": "UTC", "HOME": str(work),
                               "SOURCE_DATE_EPOCH": "946684800"}).stdout


def assemble(work, files):
    part = work / "part"
    with part.open("xb") as stream:
        stream.truncate(SIZE - OFFSET)
    tool(work, "mkfs.fat", "--invariant", "-F", "32", "-g", "64/32", "-s", "1",
         "-R", "32", "-h", str(START), "-i", "50414f53", "-n", "PAOSPI3B", "part")
    for name, data in files.items():
        staged = work / "input"
        staged.write_bytes(data)
        os.utime(staged, (946684800, 946684800))
        tool(work, "mcopy", "-m", "-i", "part", "input", "::/" + name)
    tool(work, "fsck.fat", "-n", "part")
    candidate = work / "candidate"
    with candidate.open("xb") as out, part.open("rb") as src:
        os.fchmod(out.fileno(), 0o600)
        out.write(mbr())
        out.seek(OFFSET)
        shutil.copyfileobj(src, out)
        out.flush()
        os.fsync(out.fileno())
    return candidate


def extract(work, files):
    """Read only a freshly assembled, private image. / 只回读本次私有构建。"""
    image = work / "candidate"
    require(local(image) == SIZE, "disk size mismatch")
    with image.open("rb") as stream:
        require(stream.read(SECTOR) == mbr(), "partition mismatch")
        stream.seek(OFFSET)
        boot = stream.read(SECTOR)
        require(boot[82:90] == b"FAT32   " and boot[510:] == b"\x55\xaa"
                and struct.unpack_from("<II", boot, 28) == (START, SIZE // SECTOR - START),
                "invalid FAT32 layout")
    listing = tool(work, "mdir", "-i", DISK, "-b", "::/").decode("ascii").splitlines()
    require(sorted(x.lower() for x in listing) == sorted("::/" + k for k in files),
            "unexpected FAT root")
    (work / "boot").mkdir()
    for name in files:
        data = tool(work, "mcopy", "-i", DISK, "::/" + name, "-")
        require(files[name] == data, "payload readback mismatch")
        if name in BOOT:
            (work / "boot" / name).write_bytes(data)


def readback(work, files, hashes):
    extract(work, files)
    trace = []
    with check.guest(work, hashes, True, trace) as uart:
        for i, line in enumerate(LINES):
            uart.expect(line, boot=i == 0)
        uart.quiet()
    return trace


def build(bundle, vendor, output, board_pin, vendor_pin):
    require(sys.platform == "linux" and os.geteuid() != 0, "requires unprivileged Linux")
    bundle, vendor, output = (p.absolute() for p in (bundle, vendor, output))
    local(output.parent, directory=True)
    require(bundle not in output.parents and vendor not in output.parents
            and not os.path.lexists(output), "need a fresh external file")
    files = vendor_files(vendor, vendor_pin)
    hashes = check.verify(bundle, board_pin)
    for name, limit in BOOT.items():
        data = read(bundle / "boot" / name, limit)
        require(sha(data) == hashes["boot/" + name], "board input changed")
        files[name] = data
    with tempfile.TemporaryDirectory(dir=output.parent) as scratch:
        work = Path(scratch)
        candidate = assemble(work, files)
        trace = readback(work, files, hashes)
        digest = sha(read(candidate, SIZE))
        os.link(candidate, output)
    return dict(board_manifest=board_pin, vendor_manifest=vendor_pin,
                image_bytes=SIZE, image_sha256=digest,
                qemu="direct_extracted_probe", trace=trace)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    build_cmd = commands.add_parser("build", allow_abbrev=False)
    for name in ("bundle", "vendor", "output"):
        build_cmd.add_argument(name, type=Path)
    build_cmd.add_argument("--board-sha256", required=True)
    build_cmd.add_argument("--vendor-sha256", required=True)
    serial_cmd = commands.add_parser("serial", allow_abbrev=False)
    serial_cmd.add_argument("input", type=Path)
    serial_cmd.add_argument("--sha256", required=True)
    args = parser.parse_args()
    try:
        if args.command == "build":
            result = build(args.bundle, args.vendor, args.output, args.board_sha256,
                           args.vendor_sha256)
        else:
            result = capture(args.input, args.sha256)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print("FAIL pi3b", exc if isinstance(exc, Failure) else type(exc).__name__, file=sys.stderr)
        return 1
    print(json.dumps(dict(result, schema="paos.pi3b.bench.v1", physical_evidence="not_run",
                          firmware_boot_verified=False, activation_allowed=False),
                     sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
