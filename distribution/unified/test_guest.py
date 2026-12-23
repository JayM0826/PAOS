"""Controller checks without guest devices or remote calls. / 不接触设备或外部服务的控制器测试。"""
from contextlib import nullcontext, redirect_stdout
from io import StringIO
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

if sys.platform == "linux":
    from ..resident import assistant, guest as resident
    from . import guest, history, indicator, panel, reports, services, notestore, filestore


@unittest.skipUnless(sys.platform == "linux", "Linux guest controller")
class Boot(unittest.TestCase):
    def test_role_user_and_resources_precede_enrollment(self):
        with patch.object(guest.identity, "boot") as boot:
            with patch.object(guest.os, "geteuid", return_value=0):
                self.assertRaises(PermissionError, guest.run, "desktop")
            with patch.object(guest.os, "geteuid", return_value=1101):
                self.assertRaises(PermissionError, guest.run, "server")
                with patch.object(services, "resources", side_effect=RuntimeError):
                    self.assertRaises(RuntimeError, guest.run, "edge")
            boot.assert_not_called()

    def test_edge_never_starts_desktop(self):
        device = SimpleNamespace(device="a" * 16, boots=1, generation=1)
        book = SimpleNamespace(completed=8)
        wire = object()
        with (patch.object(guest.os, "geteuid", return_value=1101),
              patch.object(guest.identity, "boot", return_value=device),
              patch.object(guest.core, "Ledger", return_value=nullcontext(book)),
              patch.object(indicator, "Indicator", return_value=nullcontext(wire)),
              patch.object(guest.network, "serve") as serve,
              patch.object(guest, "desktop") as desktop, redirect_stdout(StringIO())):
            guest.run("edge")
            serve.assert_called_once_with(device, book, wire)
            desktop.assert_not_called()


@unittest.skipUnless(sys.platform == "linux", "Linux guest controller")
class Controller(unittest.TestCase):
    def setUp(self):
        self.device = Mock(device="1" * 16, allowed=True, boots=1, generation=1,
                           domain="a" * 64, enrollment="b" * 64)
        self.book = SimpleNamespace(role="desktop", blocked=False)
        self.worker = Mock(pid=900, remaining=9700, route="online-fixture")
        self.worker.decide.return_value = "compare"
        self.peer = Mock(samples=(300, 100), low=(False, True))
        self.keys = Mock()
        self.notes_store = self.enterContext(patch.object(notestore, "NotesStore")).return_value
        self.files_store = self.enterContext(patch.object(filestore, "FileStore")).return_value
        self.files_store.load.return_value = {}
        self.notes_store.load.return_value = ("", "", "")
        self.screen = Mock(alive=True)
        self.screen.render.side_effect = panel._validate
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.enterContext(patch.object(reports, "_directory", side_effect=nullcontext))
        self.read = self.enterContext(patch.object(reports, "_read"))
        self.write = self.enterContext(patch.object(reports, "_write",
                                       side_effect=lambda _, raw: setattr(self.read, "return_value", raw)))
        self.enterContext(patch.object(guest.network, "Desktop", return_value=nullcontext(self.peer)))
        self.enterContext(patch.object(assistant, "Worker", return_value=nullcontext(self.worker)))
        self.enterContext(patch.object(panel, "Panel", return_value=self.screen))
        self.enterContext(patch.object(panel, "Keyboard", return_value=self.keys))
        self.start(())

    def start(self, rows):
        self.book.history = tuple(row[0] for row in rows)
        self.book.completed = len(rows)
        self.book.remaining = 512 - len(rows)
        self.book.latest = rows[-1][0] if rows else None
        self.read.return_value = reports.encode(self.device.domain, self.device.enrollment, rows)
        self.user = reports.open_user(self.device, self.book)
        self.user.publish = Mock(wraps=self.user.publish)
        group = self.enterContext(services.Session())
        group.start("core", lambda: nullcontext(self.book))
        # Capture the actual nested dispatch class. Never open a keyboard device.
        # 取得实际的内嵌控制器，不打开键盘设备。
        with (patch.object(resident.Console, "run", autospec=True) as run,
              patch.object(reports, "open_user", return_value=self.user)):
            guest.desktop(group, self.device, self.book)
            self.console = run.call_args.args[0]
        self.console.show("ready", "READY")

    def complete(self, decide):
        self.assertEqual(decide(), "compare")
        self.book.completed += 1
        self.book.remaining -= 1
        self.book.latest = "desktop"
        self.book.history += (self.book.latest,)
        return self.book.latest

    def test_compare_renews_before_peer_and_publishes_only_after_commit(self):
        order = []

        def exchange(decide):
            order.append("open")
            result = self.complete(decide)
            order.append("commit")
            return result

        self.peer.run.side_effect = exchange
        def publish(*args, **kw):
            order.append("publish")
            return reports.User.publish(self.user, *args, **kw)
        self.user.publish.side_effect = publish
        with patch.object(services.RatedWorker, "ensure", side_effect=lambda: order.append("check")):
            self.console.dispatch("enter")
        self.assertEqual(order, ["check", "open", "commit", "publish"])
        self.worker.decide.assert_called_once_with("compare device memory")
        self.user.publish.assert_called_once_with(1, "desktop", 300, 100, low=(False, True))
        self.assertIn("RESIDENT DONE 1 desktop", self.log.getvalue())

    def test_page_nine_uses_existing_report_without_dispatch(self):
        self.start((("desktop", 300, 100, (False, True)), ("edge", 90, 90, (True, True))))
        self.read.reset_mock()
        self.device.allowed = False
        self.console.show("revoked")
        original = vars(self.book).copy()
        with (patch.object(services.RatedWorker, "ensure", side_effect=AssertionError),
              patch.object(reports, "verify", side_effect=AssertionError)):
            for key, number in zip("9oonno9", (2, 1, 1, 2, 2, 1, 2), strict=True):
                self.console.dispatch(key)
                state = self.screen.render.call_args.args[0]
                self.assertEqual((state["page"], state["completed"]), (9, 2))
                row = self.user._records[number - 1]
                self.assertEqual(state["report"], {k: row[k] for k in panel.PUBLIC})
                self.assertFalse(state["allowed"])
        self.assertEqual(self.log.getvalue().count("RESIDENT HISTORY 1 2"), 3)
        self.assertEqual(self.log.getvalue().count("RESIDENT HISTORY 2 2"), 2)
        self.assertEqual(vars(self.book), original)
        self.assertEqual(self.worker.mock_calls, [])
        self.read.assert_not_called()
        self.write.assert_not_called()
        self.device.allow.assert_not_called()
        self.assertEqual(self.peer.mock_calls, [])
        self.user.publish.assert_not_called()

    def test_empty_navigation_in_event_loop_does_not_drive_discovery(self):
        self.keys.read.side_effect = ["o", "n", "9", "o", "n", "q"]
        self.peer.tick.return_value = True
        with patch.object(resident.time, "monotonic", return_value=100):
            self.console.run()
        self.assertEqual(self.log.getvalue().count("RESIDENT HISTORY 0 0"), 2)
        self.assertEqual(self.log.getvalue().count("RESIDENT DENIED"), 2)
        self.assertEqual(self.peer.tick.call_count, 2)  # Startup and Q. / 启动和退出。
        self.peer.run.assert_not_called()
        self.user.publish.assert_not_called()

    def test_publish_resets_selection_and_approval_hides_reports(self):
        self.start((("equal", 100, 100, (True, True)),) * 2)
        self.peer.run.side_effect = self.complete
        for key in ("9", "o", "p"):
            self.console.dispatch(key)
        self.assertEqual(self.screen.render.call_args.args[0]["report"]["number"], 1)
        self.assertIsNone(self.console.snapshot("pending", True)["report"])
        self.console.dispatch("enter")
        self.assertEqual(self.screen.render.call_args.args[0]["report"]["number"], 3)
        self.console.dispatch("1")
        self.assertIsNone(self.screen.render.call_args.args[0]["report"])
        self.user.publish.assert_called_once()
        self.worker.decide.assert_called_once()

    def test_failed_revalidation_discards_history_and_blocks_dispatch(self):
        self.start((("equal", 100, 100, (False, False)),))
        self.peer.run.side_effect = self.complete
        self.console.dispatch("9")
        with patch.object(history, "browse", side_effect=reports.ReportError):
            self.console.dispatch("enter")
        for key in ("o", "n", "9", "p", "enter", "r"):
            self.console.dispatch(key)
            self.assertIsNone(self.screen.render.call_args.args[0]["report"])
        self.assertNotIn("RESIDENT HISTORY", self.log.getvalue())
        self.assertNotIn("RESIDENT DONE", self.log.getvalue())
        self.user.publish.assert_called_once()
        self.peer.run.assert_called_once()
        self.device.revoke.assert_called_once()
        self.assertFalse(self.console.dispatch("q"))

    def test_loss_after_commit_does_not_expose_stale_selection(self):
        self.start((("equal", 100, 100, (False, False)),))

        def lost(decide):
            self.complete(decide)
            raise EOFError

        self.peer.run.side_effect = lost
        for key in ("9", "enter", "9", "o", "enter"):
            self.console.dispatch(key)
        self.assertIsNone(self.screen.render.call_args.args[0]["report"])
        self.assertNotIn("RESIDENT HISTORY", self.log.getvalue())
        self.user.publish.assert_not_called()
        self.peer.run.assert_called_once()

    def test_paging_keeps_the_idle_discovery_deadline(self):
        self.peer.tick.return_value = True
        times = iter((100, 101, 102, 103))
        now = 100

        def key(**_):
            nonlocal now
            now = next(times)
            return {100: "9", 101: "o", 102: "n", 103: "q"}[now]

        self.keys.read.side_effect = key
        with patch.object(resident.time, "monotonic", side_effect=lambda: now):
            self.console.run()
        self.assertEqual(self.peer.tick.call_count, 3)  # Startup, idle, Q. / 启动、空闲、退出。
        self.peer.run.assert_not_called()

    def test_missing_frame_ack_cannot_emit_history_receipt(self):
        self.console.dispatch("9")
        self.screen.render.side_effect = OSError
        self.console.dispatch("o")
        self.assertNotIn("RESIDENT HISTORY", self.log.getvalue())
        self.assertIn("RESIDENT DISPLAY_DOWN", self.log.getvalue())
        self.console.dispatch("enter")
        self.peer.run.assert_not_called()

    def test_missing_approval_budget_live_worker_or_frame_blocks_before_renewal(self):
        with patch.object(services.RatedWorker, "ensure") as renew:
            for item, key, value in ((self.device, "allowed", False), (self.book, "blocked", True),
                                     (self.worker, "remaining", 319), (self.worker, "pid", None),
                                     (self.screen, "alive", False)):
                with patch.object(item, key, value):
                    self.console.dispatch("enter")
            renew.assert_not_called()
        self.worker.decide.assert_not_called()
        self.peer.run.assert_not_called()
        self.user.publish.assert_not_called()

    def test_display_lost_during_renewal(self):
        with patch.object(services.RatedWorker, "ensure",
                          side_effect=lambda: setattr(self.screen, "alive", False)):
            self.console.dispatch("enter")
        self.peer.run.assert_not_called()
        self.worker.decide.assert_not_called()
        self.user.publish.assert_not_called()

    def test_renewal_failure_never_claims_task(self):
        with patch.object(services.RatedWorker, "ensure", side_effect=RuntimeError):
            self.console.dispatch("enter")
        self.peer.run.assert_not_called()
        self.user.publish.assert_not_called()
        self.assertIn("RESIDENT ERROR", self.log.getvalue())

    def test_interrupted_exchange_never_publishes_or_resubmits(self):
        def lost(decide):
            decide()
            self.book.blocked = True
            raise EOFError

        self.peer.run.side_effect = lost
        self.console.dispatch("enter")
        self.console.recover()
        self.console.dispatch("enter")
        self.user.publish.assert_not_called()
        self.worker.decide.assert_called_once()
        self.peer.run.assert_called_once()

    def test_save_failure_latches_without_disabling_revocation_or_shutdown(self):
        self.peer.run.side_effect = self.complete
        self.user.publish.side_effect = reports.ReportError()
        self.console.dispatch("enter")
        self.console.dispatch("p")
        self.console.dispatch("enter")
        self.console.dispatch("r")
        self.assertFalse(self.console.dispatch("q"))
        self.user.publish.assert_called_once()
        self.peer.run.assert_called_once()
        self.peer.shutdown.assert_called_once()
        self.device.revoke.assert_called_once()
        self.assertNotIn("RESIDENT DONE", self.log.getvalue())
        self.assertIn("RESIDENT ERROR", self.log.getvalue())

    def test_rapid_worker_faults_respect_lifetime_cap(self):
        def down(pid, signal):
            self.assertEqual(pid, self.worker.pid)
            self.worker.pid = None

        self.worker.restart.side_effect = lambda: setattr(self.worker, "pid", 901)
        with patch.object(resident.os, "kill", side_effect=down) as kill:
            for _ in range(4):
                self.console.dispatch("w")
        self.assertEqual(kill.call_count, 3)
        self.assertEqual(self.worker.restart.call_count, 3)
        self.assertIsNotNone(self.worker.pid)
        self.assertEqual(self.log.getvalue().count("RESIDENT WORKER"), 3)
        self.assertIn("RESIDENT DENIED", self.log.getvalue())
        self.peer.run.assert_not_called()

    def test_idle_recovery_does_not_repeat_on_failure_or_invoke_worker(self):
        self.worker.pid = None
        self.worker.restart.side_effect = RuntimeError
        self.screen.alive = False
        self.screen.restart.side_effect = lambda: setattr(self.screen, "alive", True)
        self.console.recover()
        self.console.recover()
        self.screen.restart.assert_called_once()
        self.worker.restart.assert_called_once()
        self.worker.decide.assert_not_called()
        self.peer.run.assert_not_called()
