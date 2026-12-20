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
    require(not re.search(rb"\b(?:PAOS|DENY|HANDLE)\b", before))
    if tail == b"DENY\n" + END:
        return None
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

        def run(command, **kw):
            return boot(emulator, image, config, command, **kw)

        require(run("READ 1") is None)
        require(run("CREATE 2") is None)
        handle = run("CREATE 1", persist=True)
        require(handle is not None)
        saved = image.read_bytes()
        require(len(saved) == FLASH and saved != baseline)
        require(saved[:BEGIN] == baseline[:BEGIN] and saved[LIMIT:] == baseline[LIMIT:])
        require(run("READ 1") == handle)
        require(run("CREATE 1", persist=True) is None)
        require(image.read_bytes() == saved)
        require(run("READ 1") == handle)
        # No valid NVS page, but not blank either. / 无有效 NVS 页，也不是空白区。
        image.write_bytes(saved[:BEGIN] + bytes(LIMIT - BEGIN) + saved[LIMIT:])
        require(run("CREATE 1") is None)
        require(run("READ 1") is None)
    require(data == firmware.read_bytes())
    return {"schema": "paos.micro.bench.v1", "emulator": "esp-emu 1.5.0",
            "hardware": "not_run", "chip": "esp32s3", "boots": 8,
            "sha256": hashlib.sha256(data).hexdigest(), "reads_after_creation": 2,
            "denials": 5, "authentication": False}


if __name__ == "__main__":
    print(json.dumps(verify(sys.argv[1], Path(sys.argv[2])), sort_keys=True))
