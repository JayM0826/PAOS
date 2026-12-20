# SPDX-License-Identifier: Apache-2.0
"""Check an ESP32-S3 public NVS handle across esp-emu processes.
在多个 esp-emu 进程间检查 ESP32-S3 的公开 NVS 标记。
"""
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory


READY = b"PAOS HANDLE READY\n"
END = b"PAOS HANDLE END\n"
BEGIN, LIMIT = 0x9000, 0xf000
FLASH = 2 << 20
# Linux x86-64 binary in install_esp_emu.sh's pinned archive. / 固定包中的 Linux x86-64 可执行文件。
EMU_SHA256 = "2f6b2318ee13fad308262f486f3e4f27fb3eaae92acedc7ae04e824c6d9c6417"


def require(condition):
    if not condition:
        raise ValueError("Micro bench validation failed")


def clean_image(data):
    require(0x10000 < len(data) <= FLASH and data[0] == 0xe9)
    require(struct.unpack_from("<HBBII16s", data, 0x8000) ==
            (0x50aa, 1, 2, BEGIN, LIMIT - BEGIN, b"nvs".ljust(16, b"\0")))
    require(data[BEGIN:LIMIT] == b"\xff" * (LIMIT - BEGIN))


def reply(stdout):
    before, marker, tail = stdout.partition(READY)
    require(marker and (not before or before.endswith(b"\n")))
    require(not re.search(rb"\b(?:PAOS|DENY|HANDLE|STATUS)\b", before))
    if tail == b"DENY\n" + END:
        return None
    status = re.fullmatch(rb"STATUS ([1-9][0-9]{0,9}) ESP32S3 FLASH 2097152 NVS OK\n" + END, tail)
    if status:
        require(int(status[1]) <= 0xffffffff)
        return int(status[1])
    match = re.fullmatch(rb"HANDLE ([0-9a-f]{32})\n" + END, tail)
    require(match and len(set(bytes.fromhex(match[1].decode()))) > 1)
    return match[1]


def boot(emulator, image, config, command, *, persist=False):
    # Never pass the original image to --save-state. / 禁止让仿真器改写原始镜像。
    result = subprocess.run(
        [emulator, "--config", config, "--chip", "esp32s3",
         "--firmware", image, "--net", "user,restrict=on",
         "--console", "uart0", "--timeout", "20s",
         "--inject-on", READY.decode().strip(), "--inject", command + r"\n",
         "--exit-on", END.decode()] + (["--save-state"] if persist else []),
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        check=True, timeout=40)
    return reply(result.stdout)


def verify(emulator, firmware):
    emulator = Path(emulator).absolute()
    require(emulator.is_file() and not emulator.is_symlink())
    with emulator.open("rb") as binary:
        require(hashlib.file_digest(binary, "sha256").hexdigest() == EMU_SHA256)
    require(firmware.is_file() and not firmware.is_symlink() and firmware.stat().st_size <= FLASH)
    data = firmware.read_bytes()
    clean_image(data)
    baseline = data.ljust(FLASH, b"\xff")
    with TemporaryDirectory() as private:
        root = Path(private)
        config = root / "settings.json"
        config.write_text('{"autoupdate":false}', encoding="ascii")
        image = root / "guest.bin"
        image.write_bytes(data)

        boots = denials = reads = 0
        checkpoints = []

        def run(command, *, persist=False):
            nonlocal boots, denials, reads
            boots += 1
            result = boot(emulator, image, config, command, persist=persist)
            if result is None:
                denials += 1
            elif command == "READ 1":
                reads += 1
            return result

        def changed(previous):
            current = image.read_bytes()
            require(len(current) == FLASH and current != previous)
            require(current[:BEGIN] == baseline[:BEGIN] and current[LIMIT:] == baseline[LIMIT:])
            return current

        def unchanged(command, result, previous):
            require(run(command, persist=True) == result)
            require(image.read_bytes() == previous)

        # Keep the eight original handle checks. / 保留原标记的八次启动检查。
        unchanged("READ 1", None, baseline)
        unchanged("CREATE 2", None, baseline)
        handle = run("CREATE 1", persist=True)
        require(type(handle) is bytes)
        saved = changed(baseline)
        unchanged("READ 1", handle, saved)
        unchanged("CREATE 1", None, saved)
        unchanged("READ 1", handle, saved)
        image.write_bytes(saved[:BEGIN] + bytes(LIMIT - BEGIN) + saved[LIMIT:])
        require(run("CREATE 1") is None)
        require(run("READ 1") is None)

        # Flip the initial marker on a private copy while preserving the handle blob.
        # 在私有副本上破坏初始标记，独立的公开标记记录保持原样。
        def checkpoint_offset(sequence):
            marker = (b"PS95" + bytes.fromhex(handle.decode("ascii"))
                      + struct.pack("<II", sequence, 0xffffffff ^ sequence))
            require(saved[BEGIN:LIMIT].count(marker) == 1)
            return saved.index(marker, BEGIN, LIMIT)

        offset = checkpoint_offset(0)
        damaged = bytearray(saved)
        damaged[offset] ^= 1
        image.write_bytes(damaged)
        require(run("STATUS 1") is None)
        require(run("READ 1") is None)
        require(run("CREATE 1") is None)

        image.write_bytes(saved)
        unchanged("STATUS 10", None, saved)
        for seq in range(1, 4):
            actual = run("STATUS 1", persist=True)
            require(type(actual) is int and actual == seq)
            saved = changed(saved)
            checkpoint_offset(actual)
            checkpoints.append(actual)
            unchanged("READ 1", handle, saved)
    require(data == firmware.read_bytes())
    return {"schema": "paos.micro.bench.v2", "emulator": "esp-emu 1.5.0",
            "hardware": "not_run", "chip": "esp32s3", "boots": boots,
            "sha256": hashlib.sha256(data).hexdigest(), "reads_after_creation": reads,
            "checkpoint_sequence": checkpoints, "configured_flash_bytes": FLASH,
            "denials": denials, "authentication": False}


if __name__ == "__main__":
    print(json.dumps(verify(sys.argv[1], Path(sys.argv[2])), sort_keys=True))
