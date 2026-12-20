"""Boundaries of the one invocation runtime. / 单次运行时的边界。"""
from contextlib import redirect_stdout
from io import StringIO
from unittest import TestCase, mock
from distribution.fabric import runtime as rt, service as svc


class Protocol(TestCase):
    def test_split_reads(self):
        wire = mock.Mock()
        wire.recv.side_effect = [b"\x06", b"REA", b"D 1"]
        self.assertEqual(svc.receive(wire), "READ 1")

    def test_bounds_and_timeout(self):
        for parts in ([b"\0"], [b"\xff"], [b"\x01", b"\r"], [b"\x03", b"a", b""]):
            wire = mock.Mock()
            wire.recv.side_effect = parts
            with self.assertRaises((ValueError, EOFError)):
                svc.receive(wire)
        for text in ("", "a" * 97, "\x00", "\t", "é"):
            with self.assertRaises(ValueError):
                svc.frame(text)
        with self.assertRaises(TimeoutError):
            svc.receive(mock.Mock(), 0)

    def test_explicit_grants_and_uncertainty(self):
        for role, path in svc.STEPS.items():
            budget = svc.Budget(role)
            with self.assertRaises(PermissionError):
                budget.start(*path[-1])
            with self.assertRaises(ValueError):
                budget.confirm()
            for peer, action in path:
                with self.assertRaises(PermissionError):
                    budget.start(role, action)
                budget.start(peer, action)
                self.assertFalse(budget.complete())
                for replay in path:
                    with self.assertRaises(PermissionError):
                        budget.start(*replay)
                budget.confirm()
            self.assertTrue(budget.complete())
            with self.assertRaises(PermissionError):
                budget.start(*path[0])

    def test_lost_receipt_stops_progress(self):
        service = svc.Service.__new__(svc.Service)
        service.role = "desktop"
        service.budget = svc.Budget(service.role)
        service.budget.start("server", "probe")
        service.budget.confirm()
        service.check = mock.Mock()
        channel = mock.MagicMock()
        channel.recv.return_value = b""
        service.trust = mock.MagicMock()
        service.trust.client.return_value.__enter__.return_value = channel
        with mock.patch.object(svc, "endpoint"), redirect_stdout(StringIO()):
            with self.assertRaises(EOFError):
                service.call("edge", "sample", "READ 1", rt.jobs.parse_sample)
            with self.assertRaises(PermissionError):
                service.call("edge", "sample", "READ 1", rt.jobs.parse_sample)
        channel.sendall.assert_called_once_with(svc.frame("READ 1"))
        self.assertEqual(service.budget.pending, ("edge", "sample"))


class Roles(TestCase):
    def test_edge_checks_its_own_sample(self):
        for available, valid in ((1999, "LOW"), (2000, "NORMAL")):
            for status in ("LOW", "NORMAL"):
                service = mock.Mock()
                def serve(action, callback):
                    callback("READ 1" if action == "sample" else "RESULT 1 " + status)
                service.serve.side_effect = serve
                with mock.patch.object(rt.jobs, "sample", return_value=f"SAMPLE 1 10000 {available}"), \
                     mock.patch.object(rt.jobs, "display", return_value="ACK 1 " + status) as show, \
                     redirect_stdout(StringIO()):
                    if valid == status:
                        rt.edge(service)
                        show.assert_called_once()
                        show.call_args.kwargs["before_write"]()
                        service.check.assert_called_once_with("desktop")
                    else:
                        with self.assertRaises(ValueError):
                            rt.edge(service)
                        show.assert_not_called()

    def test_ui_consistency_and_revoke(self):
        for stage in ("complete", "wrong", "lost"):
            replies = iter(["SAMPLE 1 10000 2000", "RESULT 1 LOW" if stage == "wrong"
                            else "RESULT 1 NORMAL", "ACK 1 LOW" if stage == "lost" else "ACK 1 NORMAL"])
            def call(peer, action, text, validate):
                result = next(replies)
                validate(result)
                return result
            service = mock.Mock()
            service.call.side_effect = call
            with mock.patch.object(rt, "panel") as panel, mock.patch.object(rt, "ready"), \
                    mock.patch.object(rt.time, "sleep"), redirect_stdout(StringIO()):
                if stage == "complete":
                    rt.desktop(service)
                    service.revoke.assert_called_once_with("server")
                    panel.assert_called_once_with("NORMAL")
                else:
                    with self.assertRaises(ValueError):
                        rt.desktop(service)
                    panel.assert_not_called()

    def test_guest_user_only(self):
        with mock.patch.object(rt.os, "getuid", return_value=0), mock.patch.object(rt, "Service") as service:
            with self.assertRaises(PermissionError):
                rt.main("desktop")
            service.assert_not_called()
