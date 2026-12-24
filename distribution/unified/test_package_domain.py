"""SDK upload through the owner console to a real Core. / 经所有者控制台上传 SDK 构建包并联验真实核心。"""
from contextlib import contextmanager
from hashlib import sha256
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from sdk.apps import paos_app

from ..assistant import core
from . import agent_cli, agent_core, agent_store, domain_service


FILE = "org.demo.count"
MEM = "org.demo.memory"


@unittest.skipUnless(sys.platform == "linux" and os.getenv("PAOS_CORE_CLI"), "Linux + Rust Core")
class PackageDomain(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(core, "CLI", os.environ["PAOS_CORE_CLI"]))
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.path = self.root / "domain.img"
        self.path.write_bytes(agent_store.blank())

    @contextmanager
    def boot(self, hook=lambda stage: None):
        with agent_store.Store(self.path, hook) as store, agent_core.Runtime(self.root) as runtime:
            self.domain = domain_service.Domain(store, runtime)
            try:
                yield runtime
            finally:
                self.domain.close()

    def ask(self, line, *, error=None):
        reply = self.domain.user(agent_cli.parse(line, domain=True))
        if error:
            self.assertEqual(reply, dict(ok=False, error=error), line)
        else:
            self.assertIs(reply["ok"], True, (line, reply))
            return reply["data"]

    def package(self, app_id, version=1):
        cap, program = ("file.inspect", "value 2 *") if app_id == FILE else ("memory.read", None)
        raw = paos_app.build(app_id, version, cap, program)
        pin = sha256(raw).hexdigest()
        info = dict(id=app_id, version=version, cap=cap, pin=pin, kind="wasm" if program else "declarative")
        return info, paos_app.serial(raw, pin)

    def upload(self, app_id, version=1, *, error=None):
        info, lines = self.package(app_id, version)
        for line in lines[:-1]:
            self.assertIs(self.ask(line), True)
        result = self.ask(lines[-1], error=error)
        if not error:
            self.assertEqual(result, info)
        return info

    def test_sdk_cross_app_and_readings(self):
        with self.boot():
            self.ask("file put note hello")
            memory = self.upload(MEM)
            file = self.upload(FILE)
            self.assertEqual(self.ask("pkg list"), [file, memory])
            mf, ff = memory["pin"], file["pin"]
            for command in (f"pkg run {FILE} {mf} note", f"pkg remove {MEM} {ff}",
                            f"pkg run {FILE} {ff}", f"pkg run {FILE} {ff} missing",
                            f"pkg run {MEM} {mf} note"):
                self.ask(command, error="denied")
            self.assertEqual(self.ask("pkg history"), [])
            first = self.ask(f"pkg run {FILE} {ff} note")
            self.assertEqual(first, dict(n=1, id=FILE, version=1, pin=ff, cap="file.inspect",
                                         name="note", revision=1, status="done", reading=5, result=10))
            second = self.ask(f"pkg run {MEM} {mf}")
            reading = second["reading"]
            self.assertIs(type(reading), int)
            self.assertGreaterEqual(reading, 0)
            self.assertLess(reading, 2**31)
            self.assertEqual(second, dict(n=2, id=MEM, version=1, pin=mf, cap="memory.read",
                                          name="", revision=None, status="done", reading=reading, result=reading))
            self.assertEqual(self.ask("task list"), [])
        with self.boot():
            self.assertEqual(self.ask("pkg history"), [first, second])
            self.ask("file put note abc")
            third = self.ask(f"pkg run {FILE} {ff} note")
            self.assertEqual(third, dict(first, n=3, reading=3, result=6, revision=2))

    def test_agents_have_no_install_run_or_history_access(self):
        with self.boot():
            info = self.upload(MEM)
            _, lines = self.package(FILE)
            for actor in ("alpha", "beta"):
                for line in (*lines, "pkg abort", "pkg list", "pkg history", f"pkg run {MEM} {info['pin']}",
                             f"pkg remove {MEM} {info['pin']}"):
                    req = agent_cli.parse(line, domain=True)
                    self.assertEqual(self.domain.as_agent(actor, req), dict(ok=False, error="denied"))
            self.assertEqual(self.ask("pkg list"), [info])
            self.assertEqual(self.ask("pkg history"), [])

    def test_partial_upload_dies_on_restart_and_abort(self):
        _, lines = self.package(FILE)
        with self.boot():
            for line in lines[:-1]:
                self.assertIs(self.ask(line), True)
        with self.boot():
            self.ask("pkg commit", error="denied")
            self.ask(lines[1], error="denied")
            self.ask(lines[0])
            self.ask(lines[1])
            self.assertIs(self.ask("pkg abort"), True)
            self.ask("pkg commit", error="denied")
            self.assertEqual(self.ask("pkg list"), [])
            self.upload(FILE)

    def test_remove_preserves_receipt_and_version_floor(self):
        with self.boot():
            old = self.upload(FILE)["pin"]
            self.ask("file put note hello")
            receipt = self.ask(f"pkg run {FILE} {old} note")
            self.assertIs(self.ask(f"pkg remove {FILE} {old}"), True)
        with self.boot():
            self.assertEqual(self.ask("pkg list"), [])
            self.assertEqual(self.ask("pkg history"), [receipt])
            self.upload(FILE, error="denied")
            new = self.upload(FILE, 2)["pin"]
            self.ask(f"pkg run {FILE} {old} note", error="denied")
            self.ask(f"pkg remove {FILE} {old}", error="denied")
            self.assertEqual(self.ask(f"pkg run {FILE} {new} note"),
                             dict(receipt, version=2, n=2, pin=new))

    def test_previous_domain_without_registry(self):
        # Same domain.1 schema before package support. / 兼容加入应用包前的 domain.1 卷。
        old = domain_service.new_state()
        old.pop("packages", None)
        old["base"]["files"]["note"] = dict(version=7, text="old")
        with agent_store.Store(self.path) as store:
            store.save(old)
        with self.boot():
            self.assertEqual(self.ask("identity list")["owner"], old["identity"]["owner"])
            self.assertEqual(self.ask("pkg list"), [])
            self.assertEqual(self.ask("pkg history"), [])
            info = self.upload(FILE)
        with self.boot():
            self.assertEqual(self.ask("pkg list"), [info])
            result = self.ask(f"pkg run {FILE} {info['pin']} note")
            self.assertEqual((result["reading"], result["revision"]), (3, 7))

    def test_publication_interrupted_before_commit(self):
        with self.boot():
            self.upload(MEM)

        def cut(stage):
            if stage == "prepared":
                raise OSError("cut before publication")

        with self.boot(cut):
            self.upload(FILE, error="uncertain")
        before = self.path.read_bytes()
        with self.assertRaises(ValueError), agent_store.Store(self.path):
            self.fail("accepted a disputed volume")
        self.assertEqual(self.path.read_bytes(), before)

    def recovered_history(self):
        # Watch from before Domain construction until shutdown, including pending work.
        # 从域创建前到关机期间监控自动派发，覆盖恢复过程中的待处理操作。
        before = self.path.read_bytes()
        with patch.object(agent_core.Runtime, "app_read", autospec=True) as read:
            with self.boot():
                history = self.ask("pkg history")
            read.assert_not_called()
        self.assertEqual(self.path.read_bytes(), before)
        return history

    def test_committed_receipt_recovers_after_lost_ack(self):
        with self.boot():
            info = self.upload(FILE)
            self.ask("file put note hello")

        commits = 0

        def cut(stage):
            nonlocal commits
            if stage == "committed":
                commits += 1
                if commits == 2:
                    raise OSError("lost final acknowledgement")

        with self.boot(cut):
            self.ask(f"pkg run {FILE} {info['pin']} note", error="uncertain")
        receipts = self.recovered_history()
        self.assertEqual(len(receipts), 1)
        self.assertEqual((receipts[0]["reading"], receipts[0]["result"]), (5, 10))

    def test_interrupted_intent_never_dispatches_or_replays(self):
        with self.boot():
            info = self.upload(MEM)

        def cut(stage):
            if stage == "committed":
                raise OSError("lost intent confirmation")

        with self.boot(cut) as runtime, patch.object(runtime, "app_read", wraps=runtime.app_read) as read:
            self.ask(f"pkg run {MEM} {info['pin']}", error="uncertain")
            read.assert_not_called()
        self.assertEqual(self.recovered_history(), [
            dict(n=1, id=MEM, version=1, pin=info["pin"], cap="memory.read",
                 name="", revision=None, status="uncertain", reading=None, result=None)])

    def test_cut_before_intent_publication(self):
        with self.boot() as runtime:
            info = self.upload(MEM)
            before = self.path.read_bytes()
            with (patch.object(self.domain.store, "save", side_effect=OSError("cut before intent")) as save,
                  patch.object(runtime, "app_read", wraps=runtime.app_read) as read):
                self.ask(f"pkg run {MEM} {info['pin']}", error="uncertain")
                save.assert_called_once()
                read.assert_not_called()
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.recovered_history(), [])

    def test_cut_after_core_read_before_receipt_publication(self):
        with self.boot() as runtime:
            info = self.upload(FILE)
            self.ask("file put note hello")
            publish = self.domain.store.save
            attempted = []

            def stop_before_receipt(snapshot):
                row = snapshot["packages"]["history"][-1]
                attempted.append((row["status"], row["reading"], row["result"]))
                if row["status"] == "done":
                    raise OSError("cut before receipt")
                publish(snapshot)

            with (patch.object(self.domain.store, "save", side_effect=stop_before_receipt),
                  patch.object(runtime, "app_read", wraps=runtime.app_read) as read):
                self.ask(f"pkg run {FILE} {info['pin']} note", error="uncertain")
                read.assert_called_once()
            self.assertEqual(attempted, [("uncertain", None, None), ("done", 5, 10)])
        self.assertEqual(self.recovered_history(), [
            dict(n=1, id=FILE, version=1, pin=info["pin"], cap="file.inspect", name="note",
                 revision=1, status="uncertain", reading=None, result=None)])
