"""Linux preview supervisor, detached worker faults and optional live ABI.
Linux 预览版监管、进程故障及可选的真实接口联验。
"""
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import Mock, patch

if sys.platform == "linux":
    from ..assistant import core
    from . import service
    from .test_packages import _wire


DOC = "org.example.inspector"
MONITOR = "org.example.monitor"
REAL = ("PAOS_CORE_CLI", "PAOS_RUNNER", "PAOS_EXAMPLES")


class Volume(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))

    def install(self, path):
        raw = path.read_bytes()
        args = ["install", sha256(raw).hexdigest(), str(len(raw))]
        return service.transfer(self.s, BytesIO(raw), args)

    def call(self, *args):
        return self.s.handle(list(args))

    def grant(self, app, actor="owner"):
        return self.call("grant", app, actor, "-" if app == MONITOR else "review", "60")

    def edit(self, body, scope="review"):
        return self.s.handle(["put", scope, "a.txt", str(len(body))], body)

    def completed(self, n, status):
        with self.s.lock:
            active = self.s.active.get(n)
        if active:
            active[2].join(10)
            self.assertFalse(active[2].is_alive())
        row = self.call("task", str(n))
        self.assertEqual(row["status"], status)
        self.assertNotIn("output", row)
        return row


@unittest.skipUnless(sys.platform == "linux", "Linux volume semantics")
class SupervisorTests(Volume):
    def setUp(self):
        super().setUp()
        self.core = Mock()
        self.core.app_snapshot.side_effect = lambda n, pin, cap, read: read()
        self.enterContext(patch.object(service, "checked"))
        self.s = service.Supervisor(self.root, self.core)
        self.popen = self.enterContext(patch.object(service.subprocess, "Popen"))
        self.addCleanup(self.s.close)
        self.add_app(DOC, "document.inspect")
        self.edit(b"hello")
        self.grant(DOC)

    def add_app(self, name, tool):
        path = self.root / "module.paos"
        path.write_bytes(_wire(id=name, tool=tool))
        self.install(path)

    def hold(self):
        # Wait until the supervisor releases the lock; no sleep-based ordering.
        # 以同步事件控制完成时机，不依赖调度延时。
        gate, entered = Event(), Event()
        proc = Mock(returncode=0)
        proc.poll.return_value = 0
        proc.kill.side_effect = gate.set

        def communicate(data, timeout):
            entered.set()
            if not gate.wait(10):
                raise TimeoutError
            return b"result", None

        proc.communicate.side_effect = communicate
        self.popen.return_value = proc
        self.addCleanup(gate.set)
        return gate, entered, proc

    def test_tool_discovery_is_current_and_not_a_grant(self):
        app, = self.call("list")
        self.assertEqual(self.call("tools"), [dict(id=DOC, tool="document.inspect",
                                                    cap="documents.read", pin=app["pin"])])
        with self.assertRaises(ValueError):
            self.call("call", "document.inspect")
        self.grant(DOC, "ai")
        for wrong in ("document", "DOCUMENT.INSPECT", DOC):
            with self.assertRaises(ValueError):
                self.call("call", wrong)
        with patch.object(self.s.store, "list", return_value=[app, dict(app, id=MONITOR)]):
            for cmd in (("tools",), ("call", app["tool"]), ("invoke", app["tool"])):
                with self.assertRaises(ValueError):
                    self.call(*cmd)
        self.core.app_snapshot.assert_not_called()
        self.popen.assert_not_called()
        gate, _, _ = self.hold()
        gate.set()
        self.assertEqual(self.call("call", app["tool"]), "result")
        self.assertEqual(self.call("task", "1")["actor"], "ai")
        self.core.app_snapshot.assert_called_once()
        self.call("revoke", DOC, "owner")
        with self.assertRaises(ValueError):
            self.call("call", app["tool"])
        self.call("uninstall", DOC)
        self.assertEqual(self.call("tools"), [])

    def test_dispatch_requires_current_pin_and_dual_grants(self):
        app, = self.call("tools")
        args = ("dispatch", app["tool"], app["pin"])
        with self.assertRaises(ValueError):
            self.call(*args)
        self.grant(DOC, "ai")
        with patch.object(self.s.store, "list", return_value=[dict(app, pin="0"*64)]):
            with self.assertRaises(ValueError):
                self.call(*args)
        for invalid in (args[:2], (*args, "extra"), ("dispatch", DOC, app["pin"])):
            with self.assertRaises(ValueError):
                self.call(*invalid)
        self.core.app_snapshot.assert_not_called()
        self.popen.assert_not_called()
        gate, entered, _ = self.hold()
        n = self.call(*args)
        self.assertTrue(entered.wait(5))
        row, = self.call("tasks")
        self.assertEqual((row["n"], row["pin"], row["actor"], row["status"]),
                         (n, app["pin"], "ai", "running"))
        self.call("revoke", DOC, "ai")
        gate.set()
        self.completed(n, "failed")
        with self.assertRaises(ValueError):
            self.call(*args)
        self.assertEqual(self.call("history", DOC), [])

    def test_cancel_dispatch_never_publishes(self):
        app, = self.call("tools")
        self.grant(DOC, "ai")
        _, entered, proc = self.hold()
        n = self.call("dispatch", app["tool"], app["pin"])
        self.assertTrue(entered.wait(5))
        self.assertTrue(self.call("cancel", str(n)))
        self.completed(n, "canceled")
        proc.kill.assert_called_once()
        self.assertEqual(self.call("logs", DOC), [])

    def test_only_changed_published_puts_are_counted(self):
        with patch.object(self.s.broker, "record_event") as record:
            self.edit(b"hello")
            with self.assertRaises(ValueError):
                self.edit(b"bad\x00")
            with patch("distribution.preview.documents._publish", side_effect=OSError):
                with self.assertRaises(OSError):
                    self.edit(b"changed")
            record.assert_not_called()
            self.edit(b"changed")
            self.edit(b"changed")
            record.assert_called_once_with("put")
            self.edit(b"", "empty")
            self.assertEqual(record.call_count, 2)

    def test_cancel_drops_even_a_successful_late_reply(self):
        _, entered, proc = self.hold()
        n = self.call("start", DOC)
        self.assertTrue(entered.wait(5))
        self.assertTrue(self.call("cancel", str(n)))
        self.completed(n, "canceled")
        proc.kill.assert_called_once()
        self.assertEqual(self.call("logs", DOC), [])

    def test_regrant_does_not_resurrect_pending_result(self):
        gate, entered, _ = self.hold()
        n = self.call("start", DOC)
        self.assertTrue(entered.wait(5))
        self.call("revoke", DOC, "owner")
        self.grant(DOC)
        gate.set()
        self.completed(n, "failed")
        self.assertEqual(self.call("history", DOC), [])

    def test_snapshot_mismatch_never_launches(self):
        self.core.app_snapshot.side_effect = lambda n, pin, cap, read: read() + 1
        with self.assertRaises(ValueError):
            self.call("start", DOC)
        self.popen.assert_not_called()
        self.assertFalse(self.call("tasks"))

    def test_thread_start_failure_reaps_process(self):
        proc = self.popen.return_value
        with patch.object(service.Thread, "start", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.call("start", DOC)
        proc.kill.assert_called_once()
        proc.communicate.assert_called_once()
        self.assertFalse(self.call("tasks"))

    def test_watch_change_during_run_fails_closed(self):
        gate, entered, _ = self.hold()
        self.call("watch", DOC)
        n, = self.edit(b"changed")
        self.assertTrue(entered.wait(5))
        self.assertEqual(self.edit(b"newer"), ["stopped"])
        gate.set()
        self.completed(n, "failed")
        self.assertEqual(self.edit(b"another"), [])
        self.assertEqual(self.call("logs", DOC), [])

    def test_slot_limit_same_app_and_shutdown(self):
        apps = [DOC]
        for x in "abcd":
            apps.append("test.app." + x)
            self.add_app(apps[-1], "inspect." + x)
        for name in apps:
            self.grant(name)
        held = []
        for app in apps[:4]:
            _, entered, proc = self.hold()
            self.call("start", app)
            self.assertTrue(entered.wait(5))
            held.append(proc)
            if app == DOC:
                with self.assertRaises(ValueError):
                    self.call("start", DOC)
        for args in (("start", apps[4]), ("uninstall", DOC)):
            with self.assertRaises(ValueError):
                self.call(*args)
        self.assertEqual(self.popen.call_count, 4)
        self.s.close()
        self.assertEqual(self.s.active, {})
        for proc in held:
            proc.kill.assert_called_once()
        with self.assertRaises(ValueError):
            self.call("list")

    def test_failed_or_invalid_output_never_commits(self):
        for code, data in ((1, b"partial"), (0, b"\xff"), (0, b"x" * 262145)):
            with self.subTest(code=code, size=len(data)):
                proc = Mock(returncode=code)
                proc.communicate.return_value = data, None
                self.popen.return_value = proc
                self.completed(self.call("start", DOC), "failed")
                self.assertFalse(self.call("logs", DOC))
        proc = Mock()
        proc.communicate.side_effect = [subprocess.TimeoutExpired("worker", 30), (b"", None)]
        self.popen.return_value = proc
        self.completed(self.call("start", DOC), "failed")
        proc.kill.assert_called_once()
        self.assertEqual(proc.communicate.call_count, 2)

    def test_interrupted_upload_and_missing_scope(self):
        self.s.close()
        path = self.root / ".upload"
        path.write_bytes(b"partial")
        reopened = service.Supervisor(self.root, self.core)
        self.addCleanup(reopened.close)
        self.assertFalse(path.exists())
        with self.assertRaises(ValueError):
            reopened.handle(["grant", DOC, "owner", "missing", "30"])
        self.assertEqual(reopened.handle(["list"])[0]["id"], DOC)
        path.symlink_to(self.root / "data")
        with self.assertRaises(ValueError):
            service.Supervisor(self.root, self.core)
        self.assertTrue((self.root / "data").is_dir())

    def test_refuse_truncated_or_oversize_transfer(self):
        for count in ("-1", "3", "524289"):
            with self.assertRaises(EOFError):
                service.transfer(self.s, BytesIO(b"ab"), ["put", "review", "a.txt", count])
        self.assertFalse(self.call("tasks"))


@unittest.skipUnless(sys.platform == "linux" and all(os.getenv(k) for k in REAL),
                     "need Linux, PAOS_CORE_CLI, PAOS_RUNNER and PAOS_EXAMPLES")
class ExternalApplications(Volume):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(core, "CLI", os.environ["PAOS_CORE_CLI"]))
        self.boot()
        for name in ("inspector.paos", "monitor.paos"):
            self.install(Path(os.environ["PAOS_EXAMPLES"]) / name)
        self.edit(b"hello")
        self.grant(DOC)
        self.grant(MONITOR)

    def boot(self):
        engine = self.enterContext(service.Runtime(self.root))
        self.s = service.Supervisor(self.root, engine, os.environ["PAOS_RUNNER"])
        self.addCleanup(self.s.close)

    def test_watch_dedup_ai_and_restart(self):
        self.assertTrue(self.call("watch", DOC))
        self.assertEqual(self.edit(b"else", scope="other"), [])
        n, = self.edit("TODO\n\n待办".encode())
        self.completed(n, "done")
        first, = self.call("history", DOC)
        self.assertIn("todo=2", first)
        self.assertEqual(self.edit("TODO\n\n待办".encode()), [])
        self.assertEqual(self.edit(b"TODO"), [n+1])
        self.completed(n+1, "done")
        with self.assertRaises(ValueError):
            self.call("invoke", "document.inspect")
        self.grant(DOC, "ai")
        tool, = [row for row in self.call("tools") if row["id"] == DOC]
        report = self.call("call", tool["tool"])
        self.assertIn("todo=1", report)
        self.call("revoke", DOC, "owner")
        self.assertEqual(self.edit(b"no launch"), [])
        with self.assertRaises(ValueError):
            self.call("invoke", "document.inspect")
        self.s.close()
        self.boot()
        self.assertEqual(self.call("history", DOC), [first, report, report])
        with self.assertRaises(ValueError):
            self.call("run", MONITOR)
        self.assertEqual(self.edit(b"no replay"), [])
        self.assertFalse(self.call("tasks"))

    def test_dispatch_with_real_core(self):
        self.grant(DOC, "ai")
        tool = next(t for t in self.call("tools") if t["id"] == DOC)
        with self.assertRaises(ValueError):
            self.call("call", tool["tool"], "0"*64)
        self.assertEqual(self.call("tasks"), [])
        n = self.call("dispatch", tool["tool"], tool["pin"])
        row = self.completed(n, "done")
        self.assertEqual((row["id"], row["pin"], row["actor"]), (DOC, tool["pin"], "ai"))
        self.assertGreater(row["bytes"], 0)
        self.assertIn("files=1", self.call("logs", DOC)[0])

    def test_independent_processes_overlap(self):
        # Hold both workers at stdin until both real PIDs exist.
        # 两个应用进程均已启动后再送入真实快照。
        original = subprocess.Popen.communicate
        gate = Event()

        def hold(proc, *args, **kwargs):
            if not gate.wait(10):
                raise TimeoutError
            return original(proc, *args, **kwargs)

        with patch.object(subprocess.Popen, "communicate", hold):
            try:
                a = self.call("start", DOC)
                b = self.call("start", MONITOR)
                with self.s.lock:
                    procs = [self.s.active[n][1] for n in (a, b)]
                    self.assertNotEqual(procs[0].pid, procs[1].pid)
                    self.assertTrue(all(p.poll() is None for p in procs))
            finally:
                gate.set()
            for n in (a, b):
                self.assertGreater(self.completed(n, "done")["bytes"], 0)
        self.assertIn("files=1", self.call("logs", DOC)[0])
        self.assertIn("memory_mib=", self.call("logs", MONITOR)[0])
