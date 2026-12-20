"""Controller contracts across visible states. / 控制器状态与权限联验。"""
from contextlib import redirect_stdout
from io import StringIO
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from . import guest, panel


class Controller(unittest.TestCase):
    def setUp(self):
        self.device = Mock(device="01"*8, allowed=False, boots=1, generation=1)
        self.worker = Mock(pid=99, route="online-fixture", remaining=9700)
        self.ledger = SimpleNamespace(blocked=False, remaining=512, completed=0, latest=None)
        self.peer, self.keys = Mock(), Mock()
        self.screen = Mock(alive=True)
        self.screen.render.side_effect = panel._check
        self.loop = guest.Console(self.device, self.ledger, self.peer, self.worker,
                                  self.screen, self.keys)
        self.events = self.enterContext(redirect_stdout(StringIO()))
        self.loop.show("ready", "READY")

    def test_confirmation_is_armed_after_render_and_must_be_fresh(self):
        order = []
        self.screen.render.side_effect = lambda s: order.append(s["approval"])
        self.keys.arm.side_effect = lambda: order.append("armed")
        self.keys.read.side_effect = lambda **_: order.append("read") or "y"
        self.device.allow.side_effect = lambda: order.append("granted")
        self.loop.dispatch("y")
        self.device.allow.assert_not_called()
        order.clear()
        self.loop.dispatch("a")
        self.assertEqual(order, [True, "armed", "read", "granted", False, "armed"])

    def test_grant_requires_live_screen_and_positive_key(self):
        for response in ("invalid", "n", None):
            self.keys.read.return_value = response
            self.loop.dispatch("a")
        def lost(**_):
            self.screen.alive = False
            return "y"
        self.keys.read.side_effect = lost
        self.loop.dispatch("a")
        self.device.allow.assert_not_called()

    def test_panel_failure_blocks_effect_but_preserves_revocation_and_shutdown(self):
        self.screen.render.side_effect = OSError
        self.device.allowed = True
        self.loop.dispatch("a")
        self.loop.dispatch("enter")
        self.loop.dispatch("r")
        self.assertFalse(self.loop.dispatch("q"))
        self.keys.read.assert_not_called()
        self.device.revoke.assert_called_once()
        self.peer.run.assert_not_called()
        self.peer.shutdown.assert_called_once()

    def test_existing_grant_does_not_trap_revoke_in_a_second_prompt(self):
        self.device.allowed = True
        self.loop.dispatch("a")
        self.loop.dispatch("r")
        self.keys.read.assert_not_called()
        self.device.revoke.assert_called_once()
        self.assertNotIn("RESIDENT CONFIRM", self.events.getvalue())

    def test_no_dispatch_without_both_budgets_and_grant(self):
        self.loop.dispatch("enter")
        self.device.allowed = True
        self.worker.remaining = 319
        self.loop.dispatch("enter")
        self.worker.remaining = 320
        self.ledger.blocked = True
        self.loop.dispatch("enter")
        self.ledger.blocked = False
        self.worker.pid = None
        self.loop.dispatch("enter")
        self.peer.run.assert_not_called()
        self.worker.decide.assert_not_called()
        self.assertEqual(self.events.getvalue().count("RESIDENT DENIED"), 4)

    def test_an_interrupted_operation_stays_blocked_across_panel_restart(self):
        def cut(decide):
            decide()
            self.ledger.blocked = True
            raise EOFError
        self.device.allowed = True
        self.peer.run.side_effect = cut
        self.loop.dispatch("enter")
        self.loop.dispatch("p")
        self.loop.dispatch("enter")
        self.worker.decide.assert_called_once_with("compare device memory")
        self.peer.run.assert_called_once()
        self.screen.restart.assert_called_once()
        self.assertIn("RESIDENT ERROR", self.events.getvalue())
        self.assertNotIn("RESIDENT DONE", self.events.getvalue())

    def test_idle_health_restarts_once_and_does_not_run_a_task(self):
        self.worker.pid = None
        self.worker.restart.side_effect = RuntimeError
        self.keys.read.side_effect = [None, None, "q"]
        self.peer.tick.return_value = True
        self.loop.run()
        self.worker.restart.assert_called_once()
        self.peer.run.assert_not_called()

    def test_fault_injection_only_targets_owned_child(self):
        with patch.object(guest.os, "kill") as kill:
            kill.side_effect = lambda *_: setattr(self.worker, "pid", None)
            self.worker.restart.side_effect = lambda: setattr(self.worker, "pid", 101)
            self.loop.dispatch("w")
        kill.assert_called_once_with(99, guest.signal.SIGKILL)
        self.assertIn("RESIDENT WORKER", self.events.getvalue())
        self.assertEqual(self.loop.snapshot("worker", False)["worker"], 101)
        self.peer.run.assert_not_called()

    def test_page_selection_discloses_only_bounded_view(self):
        for num in range(1, 9):
            self.loop.dispatch(str(num))
            snapshot = self.screen.render.call_args.args[0]
            self.assertEqual(snapshot["page"], num)
            self.assertEqual(set(snapshot), panel.FIELDS)
        self.device.allow.assert_not_called()
        self.peer.run.assert_not_called()

    def test_role_gate_before_identity(self):
        with patch.object(guest.identity, "boot") as boot:
            with self.assertRaises(PermissionError):
                guest.run("server")
            with patch.object(guest.os, "geteuid", return_value=0):
                with self.assertRaises(PermissionError):
                    guest.run("edge")
            boot.assert_not_called()
