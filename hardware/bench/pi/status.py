"""Build a private Pi 3B status image from the reviewed board and firmware.
从已复核的板包和固件构建树莓派 3B 私有状态镜像。
"""
import argparse
import gzip
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory

from distribution.constellation.machines import Failure, MIB, local, read, require, sha
from distribution.pc.state_pack import write_newc
from hardware.armboard import check
from . import __main__ as pi


# Exact reviewed batch 82 inputs. Never derive trust from the new output.
# 仅接受第 82 批已复核的输入，禁止从本次输出反推可信摘要。
BOARD = "a40f65ad6c915e14cbb2fdc51c1815c3ed7c6a7631362f76e568b320d7f426b0"
VENDOR = "341fe4f6c4212be41efec19c95f10e025e0cd7230a8e4634378567c135d12901"
NOTICE = "b42abc27eb1f944c7082a8358cec668fa680b3db8f9690f37e48b59ff8f4d795"
COPYRIGHT = "COPYRIGHT.raspi-firmware"
PROFILE = "PI3B PL011 MMC CPU4 RAM512+"
INIT = "boot/probe.gz"


def compile_probe(work):
    program = work / "status"
    subprocess.run(["aarch64-linux-gnu-gcc", "-static", "-s", "-std=c11", "-O2",
                    "-fstack-protector-strong", "-D_FORTIFY_SOURCE=2", "-Wall",
                    "-Wextra", "-Werror", Path(__file__).with_suffix(".c"), "-o", program],
                   stdin=subprocess.DEVNULL, check=True, timeout=90)
    binary = read(program, MIB)
    require(binary[:7] == b"\x7fELF\x02\x01\x01" and binary[18:20] == b"\xb7\0",
            "expected AArch64 ELF")
    entries = {name: (stat.S_IFDIR | 0o755, b"") for name in ("dev", "sys")}
    entries["init"] = (stat.S_IFREG | 0o755, binary)
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, filename="", mode="wb", mtime=0) as stream:
        write_newc(stream, entries)
    return buf.getvalue()


def exercise(folder, hashes):
    trace = []
    with check.guest(folder, hashes, True, trace) as uart:
        uart.expect("PAOS STATUS READY", boot=True)
        for request, number in (("STATUS 2", None), ("STATUS 1", 1), ("STATUS 1", None),
                                ("OTHER", None), ("STATUS 2", 2), ("STATUS 3", 3)):
            uart.send((request + "\n").encode("ascii"))
            uart.expect("DENY" if number is None else f"PAOS STATUS {number} {PROFILE}")
        uart.send(b"END\n")
        uart.expect("PAOS STATUS END")
        uart.quiet()
    return trace


def inputs(bundle, vendor):
    hashes = check.verify(bundle, BOARD)
    files = pi.vendor_files(vendor, VENDOR)
    notice = read(vendor.parent / COPYRIGHT, 32 * 1024)
    require(sha(notice) == NOTICE, "wrong firmware notice")
    for name, limit in pi.BOOT.items():
        if "boot/" + name != INIT:
            data = read(bundle / "boot" / name, limit)
            require(sha(data) == hashes["boot/" + name], "board input changed")
            files[name] = data
    return files, hashes, notice


def build(bundle, vendor, output):
    require(sys.platform == "linux" and os.geteuid() != 0, "requires unprivileged Linux")
    bundle, vendor, output = (p.absolute() for p in (bundle, vendor, output))
    local(output.parent, directory=True)
    require(output.name not in ("", ".", "..") and not os.path.lexists(output)
            and bundle not in output.parents and vendor not in output.parents,
            "need a fresh external directory")
    files, hashes, notice = inputs(bundle, vendor)
    with TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp)
        files["probe.gz"] = compile_probe(work)
        hashes[INIT] = sha(files["probe.gz"])
        image = pi.assemble(work, files)
        pi.extract(work, files)
        trace = exercise(work, hashes)
        result = dict(schema="paos.pi3b.status.v1", board_manifest=BOARD, vendor_manifest=VENDOR,
                      image_bytes=pi.SIZE, image_sha256=sha(read(image, pi.SIZE)),
                      payload_sha256={name: sha(data) for name, data in files.items()},
                      profile=PROFILE, qemu="direct_extracted_status", trace=trace,
                      firmware_boot_verified=False, activation_allowed=False,
                      physical_evidence="not_run")
        kit = work / "kit"
        kit.mkdir(mode=0o700)
        image.rename(kit / "pi3b.img")
        (kit / COPYRIGHT).write_bytes(notice)
        report = (json.dumps(result, sort_keys=True) + "\n").encode("ascii")
        (kit / "report.json").write_bytes(report)
        record = (f"{NOTICE}  {COPYRIGHT}\n{result['image_sha256']}  pi3b.img\n"
                  f"{sha(report)}  report.json\n").encode("ascii")
        (kit / "SHA256SUMS").write_bytes(record)
        require(not os.path.lexists(output), "output already exists")
        kit.rename(output)
        return dict(result, manifest_sha256=sha(record))


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False, description=__doc__)
    for name in ("bundle", "vendor", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        report = build(args.bundle, args.vendor, args.output)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print("FAIL pi3b status", exc if isinstance(exc, Failure) else type(exc).__name__,
              file=sys.stderr)
        return 1
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
