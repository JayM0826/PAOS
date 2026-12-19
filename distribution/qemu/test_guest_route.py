"""Host-only routing frames and recovery / 仅在主机验证路由帧与拒绝后恢复。

G3/G5/G6 WP-033B/053A/060 · ADR-029 · REQ-098/104
Synthetic CLI replies only. No inference or boot evidence. / 模拟回复，不验证推理或启动。
"""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


BASH = Path(os.environ["ProgramFiles"]) / "Git/bin/bash.exe" if os.name == "nt" else "bash"
REJECT = b"PAOS_REPLY rejected null"
STATUS = b'{"mode":"LOCAL_SIMULATION_ONLY"}'
HARNESS = r"""
busybox() {
    case "$*" in
        'id -u') echo 65534 ;;
        'dd bs=1 count=1'|'tr '*) "$@" ;;
        'hexdump '*) /usr/bin/od -An -tx1 | /usr/bin/tr -d ' \n' ;;
        *) exit 90 ;;
    esac
}
paos-locald() { echo unexpected >> calls; exit 91; }
paos() {
    printf '%s|' "$*" >> calls
    if [ "$#" = 2 ] && [ "$1" = ./state/paos/pilot.db ] && [ "$2" = status ]; then
        printf '\n' >> calls
        printf '%s' "$STATUS_JSON"
        return
    fi
    test "$#" = 1 || exit 92
    /bin/cat > payload
    /bin/cat payload >> calls
    printf '\n' >> calls
    case "$(<payload)" in
        0078|ff) echo INVALID >&2; return 1 ;;
        78) echo "$SUCCESS"; echo UNAVAILABLE >&2; return 1 ;;
    esac
    case "$1" in
        route-standard) printf '%s' "$SUCCESS" ;;
        route-precise) printf '%s' "$PRECISE" ;;
        route-limited) printf '%s' "$LIMITED" ;;
        *) exit 93 ;;
    esac
}
. ./guest
"""


def decision(operation="standard", **fields):
    return json.dumps(dict(mode="LOCAL_ROUTE", operation=operation, charge=0, **fields),
                      separators=(",", ":"))


SUCCESS = decision(
    budget_kib=8192, standard="status-v1", compact_score=66, context_score=83,
    selected="compact", reason="ELIGIBLE", dispatches=1,
    result=dict(mode="LOCAL_INTENT", profile="compact", label="system",
                budget_kib=8192, estimated_kib=4096, elapsed_us=7))
LIMITED = decision(budget_kib=1024, reason="NO_MATCH", dispatches=0)
PRECISE = decision(
    operation="precise", budget_kib=8192, standard="status-v1", compact_score=66, context_score=83,
    selected="context", reason="ELIGIBLE", dispatches=1,
    result=dict(mode="LOCAL_INTENT", profile="context", label="system",
                budget_kib=8192, estimated_kib=8192, elapsed_us=7))


class GuestRoute(unittest.TestCase):
    def dialogue(self, cases, resume=False):
        frames, calls, expected = [], [], []
        for frame, command, reply in cases:
            frames.append(frame)
            if command:
                payload = frame.split(b" ", 1)[1]
                calls.append(command + b"|" + payload.hex().encode() + b"\n")
            expected.extend([b"PAOS_READY 65534", reply])
        frames.extend([b"status", b"quit", b""])
        calls.append(b"./state/paos/pilot.db status|\n")
        expected.extend([b"PAOS_READY 65534", b"PAOS_REPLY status " + STATUS,
                         b"PAOS_READY 65534", b"PAOS_REPLY quit null"])
        delimiter = b"\r" if resume else b"\n"
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            script = Path(__file__).with_name("console.sh").read_text(encoding="utf-8")
            (root / "guest").write_bytes(script.replace("/state", "./state").encode())
            (root / "calls").write_bytes(b"")
            env = dict(os.environ, SUCCESS=SUCCESS, LIMITED=LIMITED, PRECISE=PRECISE,
                       STATUS_JSON=STATUS.decode())
            env.pop("BASH_ENV", None)
            result = subprocess.run(
                [BASH, "--noprofile", "--norc", "-c", HARNESS, "fixture",
                 "cr" if resume else "lf", "console-resume" if resume else "console-first"],
                cwd=root, env=env, input=delimiter.join(frames), capture_output=True, timeout=120)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stderr, b"")
            self.assertEqual((root / "calls").read_bytes(), b"".join(calls))
            banner, *lines = result.stdout.splitlines()
            self.assertTrue(banner.startswith(b"Commands "))
            self.assertEqual(lines, expected)

    def test_selection_refusal_and_empty_frames(self):
        self.dialogue([
            (b"route show memory usage", b"route-standard", b"PAOS_REPLY route " + SUCCESS.encode()),
            (b"limit show memory usage", b"route-limited", b"PAOS_REPLY route " + LIMITED.encode()),
            (b"precise show memory usage", b"route-precise", b"PAOS_REPLY route " + PRECISE.encode()),
            (b"precise ", None, REJECT),
            (b"preciseX show memory usage", None, REJECT),
            (b"route ", None, REJECT),
            (b"limit ", None, REJECT),
        ])

    def test_invalid_bytes_and_failed_output(self):
        self.dialogue([
            (b"route \0x", b"route-standard", REJECT),
            (b"limit \xff", b"route-limited", REJECT),
            (b"route x", b"route-standard", REJECT),
            (b"precise \0x", b"route-precise", REJECT),
            (b"precise \xff", b"route-precise", REJECT),
            (b"precise x", b"route-precise", REJECT),
        ], resume=True)

    def test_precise_boundary_and_drain(self):
        full = "查".encode() * 32
        self.dialogue([
            (b"precise " + full, b"route-precise", b"PAOS_REPLY route " + PRECISE.encode()),
            (b"precise " + full + b"x", None, REJECT),
            (b"precise " + full + b"xquit", None, REJECT),
        ], resume=True)

    def test_byte_boundary_and_drain(self):
        full = "查".encode() * 32
        self.dialogue([
            (b"limit " + full, b"route-limited", b"PAOS_REPLY route " + LIMITED.encode()),
            (b"route " + full + b"x", None, REJECT),
            (b"limit " + full + b"xrevoke", None, REJECT),
        ])


if __name__ == "__main__":
    unittest.main()
