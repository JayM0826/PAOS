# SPDX-License-Identifier: Apache-2.0
"""Boot an ESP32-S3 image and challenge the Micro dispatcher via UART0."""

import subprocess
import sys
import tempfile
from pathlib import Path

READY = b"MICRO READY lux.read lamp.set"
# Each exchange starts from a fresh boot. Match the last response through LF.
CASES = (
    (r"SET 1 ON\nPOLL 2\nLONGPOLL 1\nPOLL 1\nSET 1 ON\n",
     b"DENY\nDENY\nDENY\nLUX 1 12\nACK 1 ON"),
    (r"POLL 1\nSET 1 ON\nSET 1 ON\nSET 1 OFF\n",
     b"LUX 1 12\nACK 1 ON\nACK 1 ON\nDENY"),
)


def check(stdout, expected):
    marker = READY + b"\n"
    before, _, replies = stdout.partition(marker)
    if (stdout.count(marker) != 1 or (before and not before.endswith(b"\n"))
            or replies != expected + b"\n"):
        raise ValueError(f"unexpected UART0 output: {stdout[-1000:]!r}")


def verify(emulator, image):
    with tempfile.TemporaryDirectory() as temp:
        config = Path(temp) / "settings.json"
        config.write_text('{"autoupdate":false}', encoding="ascii")
        for request, expected in CASES:
            result = subprocess.run(
                [emulator, "--config", config, "--chip", "esp32s3",
                 "--firmware", image, "--net", "user,restrict=on",
                 "--console", "uart0", "--timeout", "15s",
                 "--inject-on", READY.decode("ascii"), "--inject", request,
                 "--exit-on", expected.splitlines()[-1].decode("ascii") + "\n"],
                check=True, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, timeout=30,
            )
            check(result.stdout, expected)
            print("UART0 PASS", request, expected, flush=True)


if __name__ == "__main__":
    verify(*sys.argv[1:])
