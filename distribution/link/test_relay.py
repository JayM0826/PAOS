"""These checks exercise the launch contract with private subprocesses.
仅用本地进程检查启动和隔离约束。
"""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import relay


# Each child gets one end of a stream. The parent never reads these test tokens.
# 两端测试进程自行收发测试标记。宿主不读取通道。
CHILD = r"""
import os, sys, signal
role, mode, case = sys.argv[1:4]
fds = list(map(int,sys.argv[4:]))
def expect(fd, byte):
    if os.read(fd, 1) != byte: raise SystemExit(1)
if role == "micro":
    _, serial = fds
    os.write(serial, b"m")
    expect(serial, b"p")
    os.write(serial, b"v")
else:
    net = fds[2]
    print(role.upper(), "READY")
    if role == "edge":
        expect(net, b"h")
        if case == "stale":
            print("EDGE TLS REJECT" if mode == "generic" else "EDGE PEER REJECT")
            os.write(net, b"r")
        else:
            print("EDGE AUTH")
            os.write(net, b"a")
            expect(net, b"q")
            if case == "bad":
                if mode == "sample": print("EDGE UART")
                print("EDGE DENY")
            else:
                print("EDGE UART")
                serial = fds[3]
                expect(serial, b"m")
                if mode != "skip": print("EDGE SENSOR READY")
                os.write(serial, b"p")
                expect(serial, b"v")
                print("EDGE RESULT 1 LUX 12")
            os.write(net, b"z")
    else:
        os.write(net, b"h")
        if case == "stale":
            expect(net, b"r")
            print("FULL TLS REJECT")
        else:
            expect(net, b"a")
            print("FULL AUTH")
            os.write(net, b"q")
            expect(net, b"z")
            if case == "bad":
                print("FULL DENY")
            else:
                print("FULL RESULT 1 LUX 13" if mode == "wrong" else "FULL RESULT 1 LUX 12")
        if mode == "exit": raise SystemExit()
        if mode == "late": print("FULL BLOCKED")
signal.pause()
"""


@unittest.skipUnless(sys.platform == "linux", "Linux FD inheritance")
class TestLink(unittest.TestCase):
    def exercise(self, case, mode="ok"):
        guests = {}
        launch = relay._launch

        def substitute(stack, role, cmd, fds):
            self.assertIn("-nodefaults", cmd)
            self.assertNotIn("-net", cmd)
            self.assertNotIn("-drive", cmd)
            self.assertEqual(cmd.count("-chardev"), int(role != "full"))
            self.assertEqual(cmd.count("-serial"), 2 if role == "edge" else 1)
            self.assertEqual(cmd[cmd.index("-kernel") + 1], f"/proc/self/fd/{fds[0]}")
            self.assertEqual(len(set(fds)), len(fds))
            self.assertEqual(len(fds), {"edge": 4, "full": 3, "micro": 2}[role])
            if role != "micro":
                self.assertNotIn("-nic", cmd)
                self.assertEqual(cmd[cmd.index("-netdev") + 1], f"socket,id=link,fd={fds[2]}")
                self.assertEqual(cmd[cmd.index("-rtc") + 1], "base=utc")
                self.assertEqual(cmd[cmd.index("-initrd") + 1], f"/proc/self/fd/{fds[1]}")
                bus = "pci" if role == "full" else "device"
                self.assertIn(f"virtio-rng-{bus}", cmd)
                self.assertEqual(cmd.count("-device"), 2)
                self.assertTrue(any(s.startswith(f"virtio-net-{bus},") and "netdev=link," in s
                                    for s in cmd))
                args = cmd[cmd.index("-append") + 1].split()
                self.assertIn(f"paos.role={role}", args)
                self.assertEqual("paos.bad=1" in args, role == "full" and case == "bad")
                self.assertEqual(cmd.count("-netdev"), 1)
            else:
                self.assertIn("enable=off", cmd)
                self.assertEqual(cmd[cmd.index("-nic") + 1], "none")
                self.assertNotIn("-netdev", cmd)
            if role != "full":
                self.assertIn(f"socket,id=wire,fd={fds[-1]}", cmd)
            args = [sys.executable, "-I", "-u", "-c", CHILD, role, mode, case, *map(str, fds)]
            proc = guests[role] = launch(stack, role, args, fds)
            return proc

        try:
            with ExitStack() as stack, patch.object(relay, "_launch", substitute):
                def fd():
                    n = os.memfd_create("test")
                    stack.callback(os.close, n)
                    return n
                images = {"edge": (fd(), fd()), "full": (fd(), fd()), "micro": (fd(), None)}
                report = relay._exercise(stack, images, case)
                self.assertEqual(set(guests), {"edge", "full", "micro"} if case == "ok"
                                 else {"edge", "full"})
                return report
        finally:
            for proc in guests.values():
                self.assertIsNotNone(proc.poll())
                self.assertTrue(proc.stdout is None or proc.stdout.closed)

    def test_direct_links(self):
        r = self.exercise("ok")
        self.assertEqual(r["boots"], {"edge": 1, "full": 1, "micro": 1})
        self.assertEqual(r["trace"], [
            "edge> EDGE READY", "full> FULL READY", "edge> EDGE AUTH", "full> FULL AUTH",
            "edge> EDGE UART", "edge> EDGE SENSOR READY", "edge> EDGE RESULT 1 LUX 12",
            "full> FULL RESULT 1 LUX 12"])
        self.assertEqual(json.loads(json.dumps(r))["result"], "FULL RESULT 1 LUX 12")

    def test_negatives_do_not_boot_micro(self):
        for case in ("bad", "stale"):
            r = self.exercise(case)
            self.assertEqual(r["boots"], {"edge": 1, "full": 1, "micro": 0})
            self.assertIn("edge> EDGE DENY" if case == "bad" else "edge> EDGE PEER REJECT",
                          r["trace"])
            self.assertEqual("full> FULL AUTH" in r["trace"], case == "bad")

    def test_status_confusion_and_exit(self):
        for case, mode in (("ok", "wrong"), ("ok", "skip"), ("stale", "generic"),
                           ("bad", "sample"), ("stale", "exit"), ("bad", "late")):
            with self.subTest(case=case, mode=mode), self.assertRaises(relay.Failure):
                self.exercise(case, mode)

    def test_timeout_cleanup(self):
        with patch.object(relay.select, "select", return_value=([], [], [])):
            with self.assertRaisesRegex(relay.Failure, "timeout"):
                self.exercise("ok")

    def test_unknown_case(self):
        with patch.object(relay, "_launch") as launch, ExitStack() as stack:
            with self.assertRaisesRegex(relay.Failure, "unknown"):
                relay._exercise(stack, {}, "broken")
            launch.assert_not_called()

    def test_input_link_refused(self):
        with TemporaryDirectory() as tmp, ExitStack() as stack:
            root = Path(tmp)
            fake = root / "micro.elf"
            fake.write_bytes(b"\x7fELF\x01\x01\x01" + bytes(9) +
                             b"\x02\x00\x28\x00\x01\x00\x00\x00" + bytes(32))
            (root / "bzImage").symlink_to(fake)
            with self.assertRaises(relay.Failure):
                relay._images(stack, root, fake, fake, fake)


if __name__ == "__main__":
    unittest.main()
