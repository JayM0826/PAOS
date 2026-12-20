# SPDX-License-Identifier: Apache-2.0
"""Check a read-only board probe under esp-emu. / 在仿真器中检查只读板级探测。"""

import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile


READY = b"PROBE READY\n"
REPORT = {
    "esp-idf": b"PROBE 1 ESP32S3 FREERTOS CHIP_API UART0 CLOCK\n",
    "zephyr": b"PROBE 1 ESP32S3 ZEPHYR BOARD_TARGET UART0 CLOCK\n",
}
CASES = (
    r"PROBE 1\n",
    r"SET 1 ON\nPROBE 2\nLONGPROBE 1\nPOLL 1\nPROBE 1\n",
)


def check(stdout, backend, denied):
    before, _, replies = stdout.partition(READY)
    # Boot logs may precede READY. No PAOS frames may precede it.
    # 允许就绪前输出启动日志，禁止出现协议消息。
    protocol = rb"(?<![A-Za-z0-9_])(?:ACK|DENY|PROBE|MICRO|SET|POLL|LUX)(?![A-Za-z0-9_])"
    if (stdout.count(READY) != 1 or (before and not before.endswith(b"\n"))
            or re.search(protocol, before)
            or replies != b"DENY\n" * denied + REPORT[backend]):
        raise ValueError("unexpected UART0 record")


def verify(emulator, image, backend):
    with tempfile.TemporaryDirectory() as temp:
        config = Path(temp) / "settings.json"
        config.write_text('{"autoupdate":false}', encoding="ascii")
        for request in CASES:
            result = subprocess.run(
                [emulator, "--config", config, "--chip", "esp32s3",
                 "--firmware", image, "--net", "user,restrict=on",
                 "--console", "uart0", "--timeout", "15s",
                 "--inject-on", READY.decode("ascii").strip(), "--inject", request,
                 "--exit-on", REPORT[backend].decode("ascii")],
                check=True, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, timeout=30,
            )
            check(result.stdout, backend, request.count(r"\n") - 1)
    with Path(image).open("rb") as binary:
        digest = hashlib.file_digest(binary, "sha256").hexdigest()
    print(json.dumps(dict(backend=backend, sha256=digest, uart0=REPORT[backend].decode().strip(),
                          emulator="esp-emu 1.5.0", boots=len(CASES), hardware="not_run"),
                     sort_keys=True))


if __name__ == "__main__":
    verify(*sys.argv[1:])
