"""Offline ask framing and recovery / 离线验证意图查询帧与拒绝后恢复。"""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


BASH = Path(os.environ["ProgramFiles"]) / "Git/bin/bash.exe" if os.name == "nt" else "bash"
REJECT = b"PAOS_REPLY rejected null"
HARNESS = r"""
busybox() {
    case "$*" in
        'id -u') echo 65534 ;;
        'dd bs=1 count=1') "$@" ;;
        'hexdump '*) /usr/bin/od -An -tx1 | /usr/bin/tr -d ' \n' ;;
        'tr '*) "$@" ;;
        *) exit 90 ;;
    esac
}
paos-locald() { echo unexpected >> calls; exit 91; }
paos() {
    printf '%s|' "$*" >> calls
    test "$#" = 1 && test "$1" = intent-hex || exit 92
    /bin/cat > payload
    /bin/cat payload >> calls
    printf '\n' >> calls
    case "$(<payload)" in
        "$SYSTEM") printf '%s' "$SYSTEM_JSON" ;;
        "$TASK") printf '%s' "$TASK_JSON" ;;
        0078) echo INVALID >&2; return 1 ;;
        78) echo UNAVAILABLE >&2; return 1 ;;
        79) echo "$TASK_JSON"; echo RESOURCE_LIMIT >&2; return 1 ;;
        *) exit 93 ;;
    esac
}
. ./guest
"""


def prediction(label):
    return json.dumps(dict(profile="context", label=label, elapsed_us=7,
                           budget_kib=8192, estimated_kib=8192, mode="LOCAL_INTENT"),
                      separators=(",", ":"))


class GuestIntent(unittest.TestCase):
    def dialogue(self, cases, resume=False):
        system = b"show memory usage"
        task = "查看任务进度".encode()
        env = dict(os.environ, SYSTEM=system.hex(), TASK=task.hex(),
                   SYSTEM_JSON=prediction("system"), TASK_JSON=prediction("task"))
        delimiter = b"\r" if resume else b"\n"
        frames = []
        expected = []
        calls = []
        for payload, forwarded, reply in cases:
            frames.append(b"ask " + payload)
            if forwarded:
                calls.append(b"intent-hex|" + payload.hex().encode() + b"\n")
            expected.extend([b"PAOS_READY 65534", reply])
        expected.extend([b"PAOS_READY 65534", b"PAOS_REPLY quit null"])
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            script = Path(__file__).with_name("console.sh").read_text(encoding="utf-8")
            (root / "guest").write_bytes(script.replace("/state", "./state").encode())
            (root / "calls").write_bytes(b"")
            result = subprocess.run(
                [BASH, "--noprofile", "--norc", "-c", HARNESS, "fixture",
                 "cr" if resume else "lf", "console-resume" if resume else "console-first"],
                cwd=root, env=env, input=delimiter.join([*frames, b"quit", b""]),
                capture_output=True, timeout=90)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stderr, b"")
            self.assertEqual((root / "calls").read_bytes(), b"".join(calls))
            banner, *lines = result.stdout.splitlines()
            self.assertTrue(banner.startswith(b"Commands "))
            self.assertEqual(lines, expected)

    def test_bilingual_and_invalid_frames(self):
        self.dialogue([
            (b"show memory usage", True, b"PAOS_REPLY intent " + prediction("system").encode()),
            ("查看任务进度".encode(), True, b"PAOS_REPLY intent " + prediction("task").encode()),
            (b"\0x", True, REJECT),
            (b"", False, REJECT),
        ])

    def test_byte_limit_and_drain(self):
        limit = "查".encode() * 32
        self.dialogue([
            (limit, True, REJECT),
            (limit + b"x", False, REJECT),
            (limit + b"xrevoke", False, REJECT),
        ])

    def test_unavailable_and_refusal_discard_output(self):
        self.dialogue([(b"x", True, REJECT), (b"y", True, REJECT)], resume=True)


if __name__ == "__main__":
    unittest.main()
