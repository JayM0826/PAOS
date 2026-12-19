"""Exercise the live path with synthetic pipes. / 用模拟串口测试在线流程。"""
from contextlib import nullcontext
from itertools import permutations
from pathlib import Path
import unittest
from unittest.mock import MagicMock, Mock, patch

from distribution.mesh import fleet


ORDER = ("server-b", "micro", "server-a", "edge")
READY = {"micro": "READY MICRO", "edge": "READY EDGE",
         "server-a": "READY SERVER", "server-b": "READY SERVER"}


class Rig:
    """Use real discovery and scheduling. Replace QEMU, polling and the TLS round trip.
    复用实际发现与调度代码，替换仿真器、就绪轮询和 TLS 往返。
    """
    def __init__(self, selected="server-b", available=20, order=ORDER):
        self.nodes = {peer: Mock() for peer in READY}
        self.poll = [([self.nodes[peer].proc.stdout], [], []) for peer in order]
        self.gateway = Mock()
        self.gateway.exchange.side_effect = lambda peer, line, *, reverse: line
        self.indicator = MagicMock()
        self.indicator.__enter__.return_value = self.nodes["micro"]
        self.nodes["micro"].sha256 = "elf"
        self.start = []
        self.sent = []
        self.wait = lambda peer, line: None
        self.registry = fleet.discovery.Registry()
        self.session = Mock(wraps=fleet.schedule.Session())
        self.inputs = [({}, "elf"), ({}, "elf")]
        pressure = "NORMAL" if available >= 20 else "LOW"
        self.rows = {peer: [line] for peer, line in READY.items()}
        self.rows["edge"].append(f"SAMPLE 1 100 {available}")
        self.rows["micro"].append("ACK 1 " + pressure)
        for server in ("server-a", "server-b"):
            free = 20480 if server == selected else 10240
            self.rows[server].append(f"CAPACITY 1 102400 {free}")
        self.rows[selected].append(f"RESULT 1 100 {available} {pressure}")
        for peer, rows in self.rows.items():
            rows.append(READY[peer].replace("READY", "BYE"))

    def guest(self, stack, role, images, folder, deadline):
        self.start.append((role, folder.name))
        node = self.nodes[folder.name]
        node.qmp.side_effect = lambda op: self.start.append((op, folder.name))
        return node

    def sender(self, peer):
        def send(line, *, before_write):
            self.wait(peer, line)
            fleet.require(before_write() is None, "denied")
            self.sent.append((peer, line))
        return send

    def run(self):
        for peer, node in self.nodes.items():
            node.receive.side_effect = self.rows[peer]
            node.send.side_effect = self.sender(peer)
        with (patch.object(fleet.sys, "platform", "linux"),
              patch.object(fleet.os, "geteuid", return_value=1001, create=True),
              patch.object(fleet.four, "inputs", side_effect=self.inputs),
              patch.object(fleet.machines.tempfile, "TemporaryDirectory", return_value=nullcontext(".")),
              patch.object(fleet.machines, "Guest", side_effect=self.guest),
              patch.object(fleet.link, "Indicator", return_value=self.indicator),
              patch.object(fleet.secure, "Links", return_value=nullcontext(self.gateway)),
              patch.object(fleet.discovery, "Registry", return_value=self.registry),
              patch.object(fleet.schedule, "Session", return_value=self.session),
              patch.object(fleet.select, "select", side_effect=self.poll)):
            return fleet.run(Path("images"), Path("indicator.elf"))


class Fleet(unittest.TestCase):
    def test_unprivileged_linux_before_any_boot(self):
        with (patch.object(fleet.sys, "platform", "linux"),
              patch.object(fleet.os, "geteuid", return_value=0, create=True),
              patch.object(fleet.machines, "fleet", side_effect=AssertionError),
              self.assertRaisesRegex(fleet.machines.Failure, "unprivileged Linux")):
            fleet.run(Path("images"), Path("indicator.elf"))

    def test_distinct_servers_all_greetings_and_guarded_round_trips(self):
        for order in permutations(ORDER):
            with self.subTest(order=order):
                rig = Rig(order=order)
                events, _ = rig.run()
                self.assertEqual(rig.start, [("edge", "edge"), ("server", "server-a"),
                                            ("server", "server-b"), ("cont", "edge"),
                                            ("cont", "server-a"), ("cont", "server-b")])
                self.assertEqual(events[:4], [[peer, "rx", READY[peer]] for peer in order])
                self.assertEqual(len(events), 26)
                wire = [[call.args[0], "rx" if call.kwargs["reverse"] else "tx", call.args[1]]
                        for call in rig.gateway.exchange.call_args_list]
                self.assertEqual(wire, events[:-4])
                self.assertEqual(events[-4:], [["edge", "shutdown", "guest-shutdown"],
                                               ["server-a", "shutdown", "guest-shutdown"],
                                               ["server-b", "shutdown", "guest-shutdown"],
                                               ["micro", "shutdown", "host-terminated"]])
                for peer in ("edge", "server-a", "server-b"):
                    rig.nodes[peer].shutdown.assert_called_once_with()
                rig.indicator.__exit__.assert_called_once_with(None, None, None)

    def test_only_winner_gets_verbatim_sample_and_micro_gets_status(self):
        for winner, available, status in (("server-a", 19, "LOW"), ("server-b", 20, "NORMAL")):
            rig = Rig(winner, available)
            _, outcome = rig.run()
            self.assertEqual(outcome, dict(selected=winner, total_kib=100, available_kib=available,
                                           pressure=status, ack="ACK 1 " + status))
            self.assertEqual(rig.sent, [("server-a", "OFFER 1"), ("server-b", "OFFER 1"),
                                        ("edge", "READ 1"), (winner, f"SAMPLE 1 100 {available}"),
                                        ("micro", "SHOW 1 " + status), ("edge", "STOP"),
                                        ("server-a", "STOP"), ("server-b", "STOP"), ("micro", "STOP")])
            rig.session.dispatch.assert_called_once_with(winner, rig.session.reserve.call_args.args[0])
            rig.session.settle.assert_called_once_with(winner)
            rig.session.abort.assert_not_called()

    def test_simultaneous_ready_streams_and_insufficient_capacity(self):
        rig = Rig()
        rig.poll = [([rig.nodes[peer].proc.stdout for peer in ORDER], [], [])]
        for peer in ("server-a", "server-b"):
            rig.rows[peer][1] = "CAPACITY 1 102400 0"
        with self.assertRaises(ValueError):
            rig.run()
        self.assertEqual(rig.sent, [("server-a", "OFFER 1"), ("server-b", "OFFER 1")])
        rig.session.abort.assert_called_once_with()

    def test_partial_last_greeting_cannot_finish_after_boot_deadline(self):
        rig = Rig()
        rig.poll = [([rig.nodes[peer].proc.stdout for peer in ORDER], [], [])]
        clock = Mock(return_value=0)

        def receive(peer, line, *, reverse):
            if peer == ORDER[-1] and line == READY[peer]:
                clock.return_value = 151
            return line

        rig.gateway.exchange.side_effect = receive
        with (patch.object(fleet.time, "monotonic", clock),
              self.assertRaisesRegex(fleet.machines.Failure, "deadline")):
            rig.run()
        self.assertFalse(rig.sent)

    def test_manifest_identity_and_incomplete_or_spoofed_discovery(self):
        for fault in ("manifest", "missing", "role", "unsolicited", "elf"):
            rig = Rig()
            slots = dict(fleet.discovery.SLOTS)
            if fault == "manifest":
                slots["server-b"] = slots["edge"]
            elif fault == "missing":
                rig.poll[-1] = ([], [], [])
            elif fault == "role":
                rig.rows["edge"][0] = "READY SERVER"
            elif fault == "unsolicited":
                rig.nodes["server-a"].quiet.side_effect = RuntimeError("duplicate READY")
            else:
                rig.nodes["micro"].sha256 = "changed"
            with (self.subTest(fault=fault), patch.object(fleet.discovery, "SLOTS", slots),
                  self.assertRaises((ValueError, RuntimeError))):
                rig.run()
            self.assertFalse(rig.sent)

    def test_invalid_capacity_or_sample_never_reaches_processing(self):
        for peer, kind in (("server-a", "CAPACITY"), ("server-b", "CAPACITY"), ("edge", "SAMPLE")):
            for payload in ("2 100 20", "1 00 0", "1 100 01", "1 0 0", "1 786433 0",
                            "1 2 3", "1 100 -1", "1 100 20\nSTOP"):
                rig = Rig()
                rig.rows[peer][1] = kind + " " + payload
                with self.subTest(peer=peer, payload=payload), self.assertRaises(fleet.machines.Failure):
                    rig.run()
                if peer != "edge":
                    self.assertNotIn(("edge", "READ 1"), rig.sent)
                rig.session.dispatch.assert_not_called()
                rig.session.abort.assert_called_once_with()

    def test_revocation_while_waiting_cannot_cross_serial_write(self):
        for command in ("OFFER 1", "READ 1", "SAMPLE 1 100 20", "SHOW 1 NORMAL"):
            for cause in ("registry", "link", "session"):
                rig = Rig()

                def revoke(peer, line):
                    if line == command:
                        if cause == "registry":
                            rig.registry.revoke(peer)
                        elif cause == "link":
                            rig.gateway.require.side_effect = ValueError("revoked")
                        else:
                            rig.session.revoke()

                rig.wait = revoke
                with self.subTest(command=command, cause=cause), self.assertRaises(ValueError):
                    rig.run()
                self.assertNotIn(command, [line for _, line in rig.sent])
                rig.session.abort.assert_called_once_with()
                rig.session.settle.assert_not_called()

    def test_reject_changed_gateway_payload_in_each_direction(self):
        for original in ("SAMPLE 1 100 20", "SHOW 1 NORMAL", "BYE MICRO"):
            rig = Rig()

            def changed(peer, line, *, reverse):
                return line + "x" if line == original else line

            rig.gateway.exchange.side_effect = changed
            with self.subTest(original=original), self.assertRaises(fleet.machines.Failure):
                rig.run()
            self.assertNotIn(original, [line for _, line in rig.sent])

    def test_inconsistent_server_result_never_reaches_micro(self):
        for result in ("RESULT 2 100 20 NORMAL", "RESULT 1 100 21 NORMAL",
                       "RESULT 1 100 20 LOW", "RESULT 1 100 20 NORMAL ", TimeoutError()):
            rig = Rig()
            rig.rows["server-b"][2] = result
            with self.subTest(result=result), self.assertRaises((RuntimeError, TimeoutError)):
                rig.run()
            rig.nodes["micro"].send.assert_not_called()
            rig.session.dispatch.assert_called_once()
            rig.session.abort.assert_called_once_with()

    def test_lost_receipt_never_retries_or_reassigns_a_sample(self):
        rig = Rig()
        rig.rows["micro"][1] = TimeoutError()
        with self.assertRaises(TimeoutError):
            rig.run()
        self.assertEqual([peer for peer, line in rig.sent if line.startswith("SAMPLE ")], ["server-b"])
        rig.session.dispatch.assert_called_once()
        rig.session.settle.assert_not_called()
        self.assertEqual(rig.session.audit().held, 1)

    def test_revoked_during_authenticated_result_read(self):
        rig = Rig()

        def receive(peer, line, *, reverse):
            if reverse and line.startswith("RESULT "):
                rig.session.revoke()
            return line

        rig.gateway.exchange.side_effect = receive
        with self.assertRaises(ValueError):
            rig.run()
        rig.nodes["micro"].send.assert_not_called()
        rig.session.settle.assert_not_called()

    def test_revoked_while_waiting_for_result_stops_before_gateway(self):
        rig = Rig()

        def replies():
            yield "READY SERVER"
            yield "CAPACITY 1 102400 20480"
            rig.registry.revoke("server-b")
            yield "RESULT 1 100 20 NORMAL"

        rig.rows["server-b"] = replies()
        with self.assertRaises(ValueError):
            rig.run()
        self.assertFalse(any(call.args[1].startswith("RESULT ")
                             for call in rig.gateway.exchange.call_args_list))
        rig.session.settle.assert_not_called()

    def test_only_complete_clean_exit_returns_evidence(self):
        for fault in ("ack", "idle", "linux", "micro", "image"):
            rig = Rig()
            if fault == "ack":
                rig.rows["micro"][1] = "ACK 1 LOW"
            elif fault == "idle":
                rig.rows["server-a"][-1] = "BYE EDGE"
            elif fault == "linux":
                rig.nodes["server-b"].shutdown.side_effect = RuntimeError("trailing bytes")
            elif fault == "micro":
                rig.indicator.__exit__.side_effect = RuntimeError("emulator exit")
            else:
                rig.inputs[-1] = ({"server.gz": "changed"}, "elf")
            with self.subTest(fault=fault), self.assertRaises(RuntimeError):
                rig.run()
            rig.session.abort.assert_called_once_with()
            rig.indicator.__exit__.assert_called_once()

    def test_live_ledger_must_agree_before_returning(self):
        for invalid in (dict(state="DISPATCHED"), dict(selected="server-a"), dict(dispatches=2),
                        dict(dispatches=True), dict(held=1), dict(charge=1)):
            rig = Rig()
            record = dict(state="SETTLED", selected="server-b", dispatches=1, held=0, charge=0)
            rig.session.audit.return_value = Mock(**(record | invalid))
            with self.subTest(invalid=invalid), self.assertRaisesRegex(fleet.machines.Failure, "settlement"):
                rig.run()
