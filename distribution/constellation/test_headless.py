"""Synthetic serial streams and QMP only. / 仅用模拟串口和 QMP，测试不启动虚拟机。"""
from contextlib import nullcontext
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

if __package__:
    from . import headless as host, machines as lab
else:
    import headless as host
    import machines as lab


def guests(sample="SAMPLE 1 100 20", result="RESULT 1 100 20 NORMAL"):
    nodes = {}
    for role, message in zip(host.ROLES, (sample, result), strict=True):
        node = Mock()
        node.receive.side_effect = ["READY " + role.upper(), message, "BYE " + role.upper()]
        nodes[role] = node
    return nodes


def machine():
    node = lab.Guest.__new__(lab.Guest)
    node.role = "edge"
    node.proc = Mock()
    node.sock = Mock()
    node.seq = 0
    node.deadline = time.monotonic() + 60
    node.control = node.serial = b""
    node.started = node.powered_off = False
    return node


class Headless(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.images, self.results = root / "images", root / "results"
        self.images.mkdir()
        self.results.mkdir()
        for name in ("vmlinuz", "edge.gz", "server.gz"):
            (self.images / name).write_bytes(name.encode())
        self.digests = lab.inputs(self.images, host.ROLES)
        self.path = self.results / host.REPORT

    def test_start_both_before_any_serial_exchange(self):
        events = []

        def create(stack, role, images, folder, deadline):
            events.append((role, "paused"))
            command = lab.command(role, images)
            for flag in ("-nic", "-monitor", "-vga", "-display"):
                self.assertEqual(command[command.index(flag) + 1], "none")
            for flag in ("-nodefaults", "-no-user-config", "-S", "-no-shutdown"):
                self.assertIn(flag, command)
            for flag in ("-net", "-netdev", "-drive", "-blockdev", "-hda", "-device", "-virtfs"):
                self.assertNotIn(flag, command)
            self.assertEqual(command[command.index("-serial") + 1], "stdio")
            self.assertNotIn("ttyS0", command[command.index("-append") + 1])
            self.assertEqual(command[command.index("-initrd") + 1], str(images / (role + ".gz")))
            self.assertEqual(folder.name, role)
            node = Mock()
            node.qmp.side_effect = lambda op: events.append((role, op))
            return node

        with patch.object(lab.tempfile, "TemporaryDirectory", return_value=nullcontext(str(self.results))):
            with lab.fleet(self.images, host.ROLES, create) as nodes:
                self.assertEqual(len(nodes), 2)
                self.assertEqual(events, [("edge", "paused"), ("server", "paused"),
                                          ("edge", "cont"), ("server", "cont")])

    def test_exact_forwarding_and_twenty_percent_boundary(self):
        for total, available, pressure in ((1, 0, "LOW"), (100, 19, "LOW"), (100, 20, "NORMAL"),
                                           (786432, 786432, "NORMAL")):
            sample = f"SAMPLE 1 {total} {available}"
            nodes = guests(sample, f"RESULT 1 {total} {available} {pressure}")
            record = host.report(self.digests, lab.Relay(guests=nodes))
            self.assertEqual(record["outcome"]["pressure"], pressure)
            self.assertEqual([c.args[0] for c in nodes["edge"].send.call_args_list], ["READ 1", "STOP"])
            self.assertEqual([c.args[0] for c in nodes["server"].send.call_args_list], [sample, "STOP"])
            for role in host.ROLES:
                nodes[role].shutdown.assert_called_once_with()
            self.path.write_bytes(json.dumps(record).encode())
            with patch.object(lab, "fleet", side_effect=AssertionError):
                host.run(self.images, self.results, True)

    def test_invalid_sample_is_never_forwarded(self):
        for sample in ("SAMPLE 2 100 20", "SAMPLE 1 0 0", "SAMPLE 1 10 11", "SAMPLE 1 0100 20",
                       "SAMPLE 1 100 00", "SAMPLE 1 786433 0", "SAMPLE 1 16777216 0",
                       "SAMPLE 1 16777217 0", "SAMPLE 1 10 1\nSTOP"):
            nodes = guests(sample=sample)
            with self.subTest(sample=sample), self.assertRaises(lab.Failure):
                host.dialogue(lab.Relay(guests=nodes))
            nodes["server"].send.assert_not_called()

    def test_replay_rejects_consistent_sample_above_guest_capacity(self):
        # An internally consistent transcript can still exceed QEMU's RAM.
        # 即使收发记录与结果一致，也不能超过分配给访客的内存。
        nodes = guests("SAMPLE 1 786432 0", "RESULT 1 786432 0 LOW")
        record = host.report(self.digests, lab.Relay(guests=nodes))
        record["outcome"]["total_kib"] = 786433
        for frame in record["transcript"]:
            frame[2] = frame[2].replace("786432", "786433")
        self.path.write_bytes(json.dumps(record).encode())
        with self.assertRaisesRegex(lab.Failure, "impossible edge memory"):
            host.run(self.images, self.results, True)

    def test_wrong_result_or_unsolicited_output_fails(self):
        for result in ("RESULT 2 100 20 NORMAL", "RESULT 1 100 20 LOW",
                       "RESULT 1 101 20 NORMAL", "RESULT 1 100 20 NORMAL "):
            with self.subTest(result=result), self.assertRaises(lab.Failure):
                host.dialogue(lab.Relay(guests=guests(result=result)))
        nodes = guests()
        nodes["server"].quiet.side_effect = lab.Failure("premature result")
        with self.assertRaises(lab.Failure):
            host.dialogue(lab.Relay(guests=nodes))
        nodes["edge"].send.assert_not_called()

    def test_replay_detects_splice_missing_shutdown_and_changed_image(self):
        good = host.report(self.digests, lab.Relay(guests=guests()))
        for position, value in ((4, ["server", "tx", "SAMPLE 1 100 21"]), (-1, None),
                                (1, ["edge", "rx", "READY SERVER"])):
            corrupt = deepcopy(good)
            if value is None:
                corrupt["transcript"].pop()
            else:
                corrupt["transcript"][position] = value
            self.path.write_bytes(json.dumps(corrupt).encode())
            with self.assertRaises(lab.Failure):
                host.run(self.images, self.results, True)
        self.path.write_bytes(json.dumps(dict(good, outcome=dict(good["outcome"], run=True))).encode())
        with self.assertRaises(lab.Failure):
            host.run(self.images, self.results, True)
        self.path.write_bytes(json.dumps(good).encode())
        (self.images / "edge.gz").write_bytes(b"another build")
        with self.assertRaises(lab.Failure):
            host.run(self.images, self.results, True)

    def test_framing_and_stopped_guest(self):
        vm = machine()
        with patch.object(lab.select, "select", return_value=([vm.proc.stdout], [], [])), \
                patch.object(lab.os, "read", side_effect=[b"READY ", b"EDGE\nextra"]):
            self.assertEqual(vm.receive(), "READY EDGE")
            with self.assertRaises(lab.Failure):
                vm.quiet()
        for data in (b"\n", b"\xff\n", b"PC\r\n", b"Z" * 128 + b"\n"):
            vm.serial = data
            with self.assertRaises(lab.Failure):
                vm.receive()
        vm.serial = b""
        with patch.object(lab.select, "select", return_value=([], [], [])), \
                patch.object(vm, "qmp", return_value={"running": False}), self.assertRaises(lab.Failure):
            vm.receive()

    def test_bye_can_arrive_during_status_query(self):
        for tail in (b"", b"unexpected\n"):
            vm = machine()
            vm.sock.recv.side_effect = [
                b'{"event":"SHUTDOWN","data":{"guest":true,"reason":"guest-shutdown"}}\n'
                b'{"id":1,"return":{"status":"shutdown","running":false}}\n',
                b'{"id":2,"return":{"status":"shutdown","running":false}}\n']
            vm.proc.wait.return_value = 0
            vm.proc.stdout.read.return_value = b""
            with patch.object(lab.select, "select", side_effect=[
                    ([], [], []), ([vm.proc.stdout], [], [])]) as poll, \
                    patch.object(lab.os, "read", return_value=b"BYE EDGE\n" + tail):
                self.assertEqual(vm.receive(), "BYE EDGE")
                self.assertEqual(poll.call_args.args[-1], 0)
            if tail:
                with self.assertRaisesRegex(lab.Failure, "trailing frames"):
                    vm.shutdown()
            else:
                vm.shutdown()
                vm.proc.wait.assert_called_once()

    def test_guest_shutdown_event_exit_and_no_trailing_output(self):
        for reason, code, tail in (("guest-shutdown", 0, b""), ("host-qmp-quit", 0, b""),
                                    ("guest-shutdown", 1, b""), ("guest-shutdown", 0, b"x")):
            vm = machine()
            event = dict(event="SHUTDOWN", data=dict(guest=True, reason=reason))
            reply = {"id": 1, "return": dict(status="shutdown", running=False)}
            vm.sock.recv.return_value = (json.dumps(event) + "\n" + json.dumps(reply) + "\n").encode()
            vm.proc.wait.return_value = code
            vm.proc.stdout.read.return_value = tail
            if reason != "guest-shutdown" or code or tail:
                with self.assertRaises(lab.Failure):
                    vm.shutdown()
            else:
                vm.shutdown()
                self.assertTrue(vm.powered_off)
