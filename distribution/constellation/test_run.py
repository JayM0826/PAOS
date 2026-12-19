"""Host relay tests with local fixtures. / 仅为独立离线夹具，不证明访客启动。"""
from contextlib import ExitStack
from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

from PIL import Image

if __package__:
    from . import run as host
else:
    import run as host


def screen(stage):
    image = Image.new("RGB", (800, 600))
    if stage != "detached":
        x = 80 + 60 * host.SCENES.index(stage)
        image.paste((240, 240, 240), (x, 130, x + 44, 160))
    stream = BytesIO()
    image.save(stream, format="PNG")
    return stream.getvalue()


def guests(available=20, pressure="NORMAL"):
    rows = {
        "desktop": [
            "PANEL 11 12", "READY DESKTOP", "PANEL 11 12", "REQUEST 1", "PANEL 11 0",
            "DETACHED 1", "PANEL 11 0", "STORED 1", "PANEL 11 13",
            f"RESTORED 1 100 {available} {pressure}", "PANEL 11 0", "BYE DESKTOP"],
        "edge": ["READY EDGE", f"SAMPLE 1 100 {available}", "BYE EDGE"],
        "server": ["READY SERVER", f"RESULT 1 100 {available} {pressure}", "BYE SERVER"],
    }
    nodes = {role: Mock(spec=host.Guest) for role in rows}
    for role, lines in rows.items():
        nodes[role].receive.side_effect = lines
    nodes["desktop"].capture.side_effect = screen
    return nodes


class Conversation(unittest.TestCase):
    def test_relay_preserves_frames_and_threshold(self):
        for available, pressure in ((20, "NORMAL"), (19, "LOW"), (0, "LOW"), (100, "NORMAL")):
            nodes = guests(available, pressure)
            bridge = host.Relay(guests=nodes)
            outcome = bridge.dialogue()
            self.assertEqual(outcome, dict(run=1, total_kib=100, available_kib=available,
                                           pressure=pressure, desktop_pid=11,
                                           initial_panel_pid=12, restored_panel_pid=13))
            self.assertEqual(host.Relay(replay=bridge.events).dialogue(), outcome)
            keys = [row.args[0] for row in nodes["desktop"].key.call_args_list]
            self.assertEqual(keys, list("sxrq"))
            self.assertEqual([e[2] for e in bridge.events if e[1] == "tx"],
                             ["READ 1", f"SAMPLE 1 100 {available}",
                              f"RESULT 1 100 {available} {pressure}", "STOP", "STOP"])
            self.assertLess(bridge.events.index(["desktop", "screen", "detached"]),
                            bridge.events.index(["edge", "tx", "READ 1"]))
            for node in nodes.values():
                node.shutdown.assert_called_once_with()

    def test_no_sampling_until_panel_gone(self):
        for fault in ("missing reap", "stale frame", "early output"):
            nodes = guests()
            if fault == "missing reap":
                events = list(nodes["desktop"].receive.side_effect)
                events[4] = "PANEL 11 12"
                nodes["desktop"].receive.side_effect = events
            elif fault == "stale frame":
                nodes["desktop"].capture.side_effect = lambda _: screen("ready")
            else:
                nodes["server"].quiet.side_effect = host.machines.Failure("unexpected early output")
            with self.subTest(fault=fault), self.assertRaises(host.machines.Failure):
                host.Relay(guests=nodes).dialogue()
            nodes["edge"].send.assert_not_called()

    def test_no_host_substitution_or_cross_task_result(self):
        for role, malformed in (("edge", "SAMPLE 2 100 20"), ("edge", "SAMPLE 1 00 0"),
                                ("edge", "SAMPLE 1 10 11"), ("edge", "SAMPLE 1 16777217 0"),
                                ("server", "RESULT 1 100 19 LOW"), ("server", "RESULT 1 100 20 LOW"),
                                ("server", "RESULT 2 100 20 NORMAL"), ("server", "RESULT 1 100 20 NORMAL ")):
            nodes = guests()
            nodes[role].receive.side_effect = ["READY " + role.upper(), malformed]
            with self.subTest(frame=malformed), self.assertRaises(host.machines.Failure):
                host.Relay(guests=nodes).dialogue()
            if role == "edge":
                nodes["server"].send.assert_not_called()
            nodes["desktop"].send.assert_not_called()

    def test_replay_rejects_process_changes_and_out_of_order_events(self):
        relay = host.Relay(guests=guests())
        relay.dialogue()
        events = relay.events
        for old, new in (("PANEL 11 12", "PANEL 11 11"), ("PANEL 11 13", "PANEL 11 12"),
                         ("PANEL 11 13", "PANEL 14 13"), ("PANEL 11 13", "PANEL 11 0"),
                         ("STORED 1", "STORED 2"), ("RESTORED 1 100 20 NORMAL", "RESTORED 1 100 20 LOW"),
                         ("guest-shutdown", "host-qmp-quit"), ("READ 1", "READ 2")):
            altered = deepcopy(events)
            next(e for e in altered if e[2] == old)[2] = new
            with self.subTest(replaced=old), self.assertRaises(host.machines.Failure):
                host.Relay(replay=altered).dialogue()
        for invalid in (events[:-1], events + events[-1:], events[1:2] + events[:1] + events[2:]):
            with self.assertRaises(host.machines.Failure):
                host.Relay(replay=invalid).dialogue()


class Evidence(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.images, self.output = self.base / "images", self.base / "evidence"
        self.images.mkdir()
        self.output.mkdir()
        for name in ("vmlinuz", "desktop.gz", "edge.gz", "server.gz"):
            (self.images / name).write_bytes(name.encode())
        self.file = self.output / host.REPORT

    def fixture(self):
        relay = host.Relay(guests=guests())
        result = relay.dialogue()
        data = host.report(host.machines.inputs(self.images), relay.events, result, relay.pngs, exact=False)
        for name, png in relay.pngs.items():
            (self.output / name).write_bytes(png)
        self.file.write_text(json.dumps(data), encoding="ascii")
        return data

    def check(self):
        host.run(self.images, self.output, offline=True)

    def test_all_machines_started_before_first_receive_and_offline_cli(self):
        nodes = guests()
        order = []
        for role, node in nodes.items():
            node.qmp.side_effect = lambda op, key=role: order.append((key, op))
        lines = nodes["desktop"].receive.side_effect

        def receive():
            order.append(("desktop", "receive"))
            return next(lines)

        def start(stack, role, images, folder, deadline):
            order.append((role, "spawn"))
            return nodes[role]

        nodes["desktop"].receive.side_effect = receive
        pixels = host.pixels

        def fixture_pixels(*args, exact):
            # Fixtures have no guest font. Exercise all other screen checks.
            # 合成画面仅跳过实际字形比对，其他画面检查照常执行。
            return pixels(*args, exact=False)

        with patch.object(host.sys, "platform", "linux"), \
                patch.object(host.os, "geteuid", return_value=65534, create=True), \
                patch.object(tempfile, "TemporaryDirectory", return_value=tempfile.TemporaryDirectory()), \
                patch.object(host, "Guest", side_effect=start), \
                patch.object(host, "pixels", side_effect=fixture_pixels) as checked:
            host.run(self.images, self.output)
        self.assertEqual([call.kwargs["exact"] for call in checked.call_args_list], [True, False])
        self.assertEqual(order[:7], [(role, op) for op in ("spawn", "cont") for role in host.machines.ROLES]
                         + [("desktop", "receive")])
        result = subprocess.run([sys.executable, "-B", host.__file__, "--check", self.images, self.output],
                                capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"offline consistency only", result.stdout)

    def test_check_is_read_only_and_fails_on_mismatch(self):
        data = self.fixture()
        before = {p: p.stat().st_mtime_ns for p in self.base.rglob("*")}
        with patch.object(subprocess, "Popen", side_effect=AssertionError):
            self.check()
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in self.base.rglob("*")})
        for change in ({"physical": "passed"}, {"outcome": data["outcome"] | {"run": True}},
                       {"keys": "srxq"}, {"unexpected": []}, {"screens_sha256": {}}):
            self.file.write_text(json.dumps(data | change), encoding="ascii")
            with self.assertRaises(host.machines.Failure):
                self.check()
        self.file.write_text('{"keys":"sxrq",' + json.dumps(data)[1:], encoding="ascii")
        with self.assertRaises(host.machines.Failure):
            self.check()
        self.file.write_text(json.dumps(data), encoding="ascii")
        (self.images / "server.gz").write_bytes(b"different")
        with self.assertRaises(host.machines.Failure):
            self.check()

    def test_changed_screens_rejected_even_with_updated_hashes(self):
        data = self.fixture()
        for name in ("detached.png", "pending.png"):
            png = screen("ready")
            (self.output / name).write_bytes(png)
            data["screens_sha256"][name] = host.machines.sha(png)
            self.file.write_text(json.dumps(data), encoding="ascii")
            with self.assertRaises(host.machines.Failure):
                self.check()
            data = self.fixture()

    def test_commands_have_one_serial_link_no_disks_and_no_network(self):
        for role in host.machines.ROLES:
            args = host.machines.command(role, self.images)
            self.assertEqual(args[args.index("-nic") + 1], "none")
            self.assertEqual(args[args.index("-serial") + 1], "stdio")
            self.assertEqual(args[args.index("-accel") + 1], "tcg")
            self.assertEqual(args[args.index("-initrd") + 1], str(self.images / (role + ".gz")))
            self.assertIn("-S", args)
            self.assertEqual(args[args.index("-vga") + 1], "std" if role == "desktop" else "none")
            self.assertNotIn("ttyS0", args[-1])
            self.assertFalse(set(args) & {"-drive", "-blockdev", "-netdev", "-virtfs", "-enable-kvm"})
        (self.output / "unrelated").write_bytes(b"user data")
        with patch.object(subprocess, "Popen", side_effect=AssertionError):
            with self.assertRaises(host.machines.Failure):
                host.run(self.images, self.output)
            with self.assertRaises(host.machines.Failure):
                host.run(self.images, self.images, offline=True)


class Transport(unittest.TestCase):
    def setUp(self):
        self.guest = object.__new__(host.Guest)
        self.guest.role = "desktop"
        self.guest.deadline = time.monotonic() + 15
        self.guest.proc, self.guest.sock = Mock(), Mock()
        self.guest.control = self.guest.serial = b""
        self.guest.seq = 0
        self.guest.started = False
        self.guest.powered_off = False
        self.guest.checking = False

    def test_serial_bounds_and_buffered_extra(self):
        self.guest.proc.poll.return_value = None
        self.guest.serial = b"PANEL 10 20\nREADY DESKTOP\n"
        self.assertEqual(self.guest.receive(), "PANEL 10 20")
        with self.assertRaises(host.machines.Failure):
            self.guest.quiet()
        self.assertEqual(self.guest.receive(), "READY DESKTOP")
        for bad in (b"hello\r\n", b"\xff\n", b"\n", b"A"*128, b"Z"*128+b"\n"):
            self.guest.serial = bad
            with self.assertRaises(host.machines.Failure):
                self.guest.receive()
        self.guest.serial = b""
        self.guest.deadline = time.monotonic() - 1
        with self.assertRaises(host.machines.Failure):
            self.guest.receive()

    def test_serial_rechecks_after_readiness_before_write(self):
        order = []
        self.guest.proc.stdin.fileno.return_value = 12

        def ready(*args):
            order.append("ready")
            return [], [self.guest.proc.stdin], []

        def guard():
            order.append("guard")

        def write(fd, data):
            order.append("write")
            return len(data)

        with patch("select.select", side_effect=ready), patch("os.write", side_effect=write) as sent:
            self.guest.send("READ 1", before_write=guard)
            self.assertEqual(order, ["ready", "guard", "write"])
            with self.assertRaises(host.machines.Failure):
                self.guest.send("READ 1", before_write=lambda: False)
            with self.assertRaisesRegex(ValueError, "revoked"):
                self.guest.send("READ 1", before_write=Mock(side_effect=ValueError("revoked")))
            with self.assertRaisesRegex(host.machines.Failure, "nested"):
                self.guest.send("READ 1", before_write=lambda: self.guest.send("READ 1"))
            with self.assertRaisesRegex(host.machines.Failure, "deadline"):
                self.guest.send("READ 1", before_write=lambda: setattr(self.guest, "deadline", 0))
            sent.assert_called_once_with(12, b"READ 1\n")

    def test_qmp_key_and_poweroff(self):
        self.guest.sock.recv.side_effect = [
            b'{"id":1,"return":{}}\n{"event":"SHUTDOWN","data":{"guest":true,',
            b'"reason":"guest-shutdown"}}\n{"id":2,"return":{"status":"shutdown","running":false}}\n']
        self.guest.key("s")
        packet = json.loads(self.guest.sock.sendall.call_args.args[0])
        self.assertEqual(packet["execute"], "send-key")
        self.assertEqual(packet["arguments"]["keys"], [dict(type="qcode", data="s")])
        self.guest.proc.wait.return_value = 0
        self.guest.proc.stdout.read.return_value = b""
        self.guest.shutdown()
        self.assertTrue(self.guest.powered_off)
        self.assertEqual(json.loads(self.guest.sock.sendall.call_args.args[0])["execute"], "quit")

    def test_screendump_converts_only_desktop_capture(self):
        image = host.decode(screen("ready"))

        def dump(op, filename):
            self.assertEqual(op, "screendump")
            self.assertEqual(Path(filename), self.guest.folder / "ready.ppm")
            image.save(filename, format="PPM")

        with tempfile.TemporaryDirectory() as folder, patch.object(self.guest, "qmp", side_effect=dump):
            self.guest.folder = Path(folder).resolve()
            self.assertEqual(host.decode(self.guest.capture("ready")).tobytes(), image.tobytes())
            self.guest.role = "edge"
            with self.assertRaises(host.machines.Failure):
                self.guest.capture("ready")

    def test_serial_does_not_hang_after_early_shutdown(self):
        self.guest.sock.recv.side_effect = [
            b'{"event":"SHUTDOWN","data":{"guest":true,"reason":"guest-shutdown"}}\n'
            b'{"id":1,"return":{"status":"shutdown","running":false}}\n']
        with patch("select.select", return_value=([], [], [])), self.assertRaisesRegex(
                host.machines.Failure, "stopped before expected frame"):
            self.guest.receive()

    def test_reject_host_poweroff_and_wrong_ids(self):
        for raw in (b'{"event":"SHUTDOWN","data":{"guest":false,"reason":"host-qmp-quit"}}\n',
                    b'{"id":2,"return":{}}\n', b'{"id":1,"error":{}}\n', b''):
            self.guest.seq = 0
            self.guest.sock.recv.side_effect = [raw]
            with self.assertRaises(host.machines.Failure):
                self.guest.qmp("query-status")

    def test_exit_stack_reaps_all_on_failure(self):
        procs = [Mock() for _ in host.machines.ROLES]
        for proc in procs:
            proc.poll.return_value = None
        with self.assertRaises(host.machines.Failure), ExitStack() as stack:
            for proc in procs:
                stack.callback(host.machines.reap, proc)
            raise host.machines.Failure("bad guest")
        for proc in procs:
            proc.kill.assert_called_once_with()
            proc.wait.assert_called_once_with(timeout=10)


if __name__ == "__main__":
    unittest.main()
