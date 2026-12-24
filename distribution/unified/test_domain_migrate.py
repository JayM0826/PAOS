"""Copy-only upgrade and fault boundaries on disposable files.
在一次性普通文件上验证只读迁移与故障边界。
"""
from contextlib import ExitStack, closing
from copy import deepcopy
import errno
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from . import agent_store, domain_migrate as upgrade, journal, recovery_guest, task_store


def _agent():
    def item(n, status):
        return dict(id=n, cap="memory.read", name="", status=status, result=None)

    lock = dict(id=1, cap="file.protect", name="note", status="done", result=1)
    return dict(schema="agent.2", files={"note": dict(text="private", version=3)},
                tasks=[lock, item(2, "approved"), item(3, "draft"), item(4, "uncertain")],
                versions=[3, None, None, None], protected=["note"])


@unittest.skipUnless(sys.platform == "linux", "Linux regular files / Linux 普通文件")
class Migration(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.source, self.target = root / "old.img", root / "new.img"
        for path in (self.source, self.target):
            path.touch(mode=0o600)
            path.write_bytes(agent_store.blank())

    def agent(self, obj=None):
        with agent_store.Store(self.source) as store:
            store.save(obj or _agent())

    def home(self):
        text = "count files"
        root = {"note": text, "1": "numeric", "cn": "查文件", "empty": ""}
        work = {"note": "second", "import1": "reserved", "long": "a" * 90}
        self.source.write_bytes(journal.blank())
        with self.source.open("r+b") as stream:
            pages = task_store.Pages(stream.fileno(), recovery_guest._METER, recovery_guest._PIN,
                                     lambda: self.fail("unexpected execution"))
            pages.commit("root", root)
            pages.commit("work", work)
            self.assertTrue(pages.meter.handle("i"))
            record = dict(identity=pages._verified()["identity"], document=sha256(text.encode()).hexdigest(),
                          action="files", generation=1, status="approved", calls=0, model=None,
                          max_output=0, input_tokens=0, output_tokens=0, label=None, result=None)
            pages.append("root", "note", text, record)
            return pages._verified()

    def load(self):
        with agent_store.Store(self.target) as store:
            return store.load()

    def test_home_mapping_and_archive(self):
        snapshot = self.home()
        self.source.chmod(0o400)
        before = self.source.read_bytes()
        with self.source.open("rb") as stream:
            import fcntl
            fcntl.flock(stream.fileno(), fcntl.LOCK_SH)
            result = upgrade.migrate(self.source, self.target)
        self.assertEqual(result, dict(source="home-v1", files=7, projected=4, archived=3, tasks=1))
        state = self.load()
        self.assertEqual(state["legacy"]["snapshot"], snapshot)
        self.assertEqual(state["base"]["tasks"], [])
        self.assertEqual(state["bindings"], [])
        files = state["base"]["files"]
        self.assertEqual({name: obj["text"] for name, obj in files.items()},
                         dict(note="count files", import1="reserved", import2="numeric", import3="second"))
        mapping = state["legacy"]["mapping"]
        self.assertIsNone(mapping["root"]["cn"])
        self.assertIsNone(mapping["root"]["empty"])
        self.assertIsNone(mapping["work"]["long"])
        mapping["work"]["note"] = "note"
        with self.assertRaises(ValueError):
            upgrade.validate_legacy(state["legacy"])
        self.assertEqual(self.source.read_bytes(), before)

    def test_max_history_fits(self):
        original = self.home()
        first = original["tasks"][0]
        done = dict(first["record"], generation=3, status="done", result=16)
        original.update(generation=390, tasks=[dict(first, id=i, record=done) for i in range(1, 129)])
        for folder in ("root", "work"):
            original[folder] = {str(i): "文" * 90 for i in range(8)}
        # Exercise the full codec and destination without replaying 390 historical writes.
        # 使用完整编码器与真实目标卷，不逐次重演 390 次旧卷写入。
        snapshot = task_store.decode(task_store.encode(original), 390)
        legacy = upgrade._archive(snapshot, "home-v1")
        with agent_store.Store(self.target) as target:
            target.save(upgrade.import_state(legacy))
        report = upgrade.summary(legacy)
        self.assertEqual((report["tasks"], report["archived"]), (128, 16))
        self.assertEqual(self.load()["legacy"]["snapshot"], original)

    def test_home_320_uncertain_meter_is_frozen(self):
        from .domain_service import Domain

        # Reproduce only the 2+1 journal shape. Missing receipt is injected,
        # not a diagnosis of the original incident. No historical disk is used.
        # 仅在全新合成卷复现 2+1 日志结构，注入回执丢失，不推断原始故障原因。
        self.source.write_bytes(journal.blank())
        runner = Mock(side_effect=TimeoutError("missing receipt"))
        raw, pin = recovery_guest._METER, recovery_guest._PIN

        def count(pages, name, action, result):
            text = "count " + action
            approval = dict(identity=pages._verified()["identity"], document=sha256(text.encode()).hexdigest(),
                            action=action, generation=1, status="approved", model=None, calls=0, max_output=0,
                            input_tokens=0, output_tokens=0, label=None, result=None)
            n = pages.append("root", name, text, approval)
            pages.update(n, dict(approval, generation=2, status="executing"))
            pages.update(n, dict(approval, generation=3, status="done", result=result))

        with self.source.open("r+b") as stream:
            pages = task_store.Pages(stream.fileno(), raw, pin, runner)
            self.assertTrue(pages.meter.handle("i"))
            self.assertTrue(pages.meter.handle("g"))
            pages.commit("root", {"demo": ""})
            pages.commit("root", {"demo": "count files"})
            for _ in range(2):
                count(pages, "demo", "files", 1)
            self.assertEqual(pages._verified()["generation"], 10)
        with self.source.open("r+b") as stream:
            pages = task_store.Pages(stream.fileno(), raw, pin, runner)
            pages.commit("root", {"demo": "count files", "zeta": ""})
            pages.commit("root", {"demo": "count files", "zeta": "count apps"})
            count(pages, "zeta", "apps", 5)
            self.assertFalse(pages.meter.handle("r"))
            self.assertFalse(pages.meter.handle("r"))
            original = pages._verified()
        runner.assert_called_once_with(raw, pin)
        self.assertEqual(original["generation"], 16)
        self.assertEqual(original["meter"], dict(identity=original["identity"], app=raw.decode("ascii"),
                                                 pin=pin, generation=3, status="uncertain", result=None))
        before = self.source.read_bytes()
        report = upgrade.migrate(self.source, self.target)
        self.assertEqual(report, dict(source="home-v1", tasks=3, files=2, projected=2, archived=0))
        runtime = Mock(healthy=True)
        with agent_store.Store(self.target) as store, closing(Domain(store, runtime)) as domain:
            self.assertEqual(domain.user(dict(op="task.list"))["data"], [])
            self.assertEqual(domain.user(dict(op="grant.list"))["data"], [])
            for n in range(1, 4):
                self.assertFalse(domain.user(dict(op="task.approve", id=n))["ok"])
                for actor in ("alpha", "beta"):
                    self.assertFalse(domain.as_agent(actor, dict(op="task.run", id=n))["ok"])
                    self.assertFalse(domain.user(dict(op="job.submit", actor=actor, id=n))["ok"])
            runtime.bind_task.assert_not_called()
            runtime.approve.assert_not_called()
            runtime.execute.assert_not_called()
            self.assertTrue(domain.user(dict(op="file.put", name="demo", text="edited"))["ok"])
        state = self.load()
        self.assertEqual(state["legacy"]["snapshot"], original)
        self.assertEqual(state["bindings"], [])
        self.assertEqual(self.source.read_bytes(), before)

    def test_agent_revoke_and_freeze(self):
        self.agent()
        before = self.source.read_bytes()
        self.target.unlink()
        report = upgrade.migrate(self.source, self.target, fresh=True)
        self.assertEqual(report, dict(source="agent.2", files=1, projected=1, archived=0, tasks=4))
        state = self.load()
        self.assertEqual(state["legacy"]["snapshot"], _agent())
        archive = deepcopy(state["legacy"])
        archive["snapshot"]["protected"].append("bad")
        with self.assertRaises(ValueError):
            upgrade.validate_legacy(archive)
        self.assertEqual(state["bindings"], [None] * 4)
        expected = _agent()
        for i in (1, 2):
            expected["tasks"][i]["status"] = "revoked"
        self.assertEqual(state["base"], expected)
        with self.assertRaises(FileExistsError):
            upgrade.migrate(self.source, self.target, fresh=True)
        with self.assertRaises(ValueError):
            upgrade.migrate(self.source, self.target)
        self.assertEqual(self.load(), state)
        self.assertEqual(self.source.read_bytes(), before)

    def test_busy_and_aliases(self):
        self.agent()
        before = self.source.read_bytes()
        with agent_store.Store(self.source), self.assertRaises(BlockingIOError):
            upgrade.migrate(self.source, self.target)
        with agent_store.Store(self.target), self.assertRaises(BlockingIOError):
            upgrade.migrate(self.source, self.target)
        with self.assertRaises(ValueError):
            upgrade.migrate(self.source, self.source)
        link = self.source.with_suffix(".link")
        link.symlink_to(self.source)
        for source, target in ((link, self.target), (self.source, link)):
            with self.assertRaises(ValueError):
                upgrade.migrate(source, target)
        self.assertEqual(self.source.read_bytes(), before)
        self.assertEqual(self.load(), {})

    def test_domain_never_binds_archived_tasks(self):
        from .domain_service import Domain

        self.agent()
        report = upgrade.migrate(self.source, self.target)
        runtime = Mock(healthy=True)
        with agent_store.Store(self.target) as store, closing(Domain(store, runtime)) as domain:
            self.assertEqual(domain.user(dict(op="legacy.status"))["data"], report)
            self.assertEqual(domain.user(dict(op="grant.list"))["data"], [])
            self.assertFalse(domain.user(dict(op="file.put", name="note", text="replace"))["ok"])
            for n in range(1, 5):
                self.assertFalse(domain.user(dict(op="task.approve", id=n))["ok"])
                for actor in ("alpha", "beta"):
                    self.assertFalse(domain.user(dict(op="job.submit", actor=actor, id=n))["ok"])
            runtime.bind_task.assert_not_called()
            runtime.approve.assert_not_called()
            runtime.execute.assert_not_called()
            self.assertTrue(domain.user(dict(op="file.unprotect", name="note"))["ok"])
            self.assertTrue(domain.user(dict(op="file.put", name="note", text="replace"))["ok"])
        self.assertEqual(self.load()["legacy"]["snapshot"], _agent())

    def test_damage_and_invalid_archive(self):
        self.assertEqual(upgrade.summary(None), dict(source=None, files=0, archived=0, projected=0, tasks=0))
        self.agent()
        for raw in (self.source.read_bytes(), journal.blank()):
            damaged = bytearray(raw)
            damaged[-1] ^= 1
            self.source.write_bytes(damaged)
            with self.assertRaises(ValueError):
                upgrade.migrate(self.source, self.target)
            self.assertEqual(self.source.read_bytes(), damaged)
        self.source.write_bytes(agent_store.blank())
        self.agent(dict(_agent(), schema="agent.1"))
        with self.assertRaises(ValueError):
            upgrade.migrate(self.source, self.target)
        self.assertEqual(self.load(), {})

    def test_torn_home_head_and_blank_source_rejected(self):
        self.home()
        torn = bytearray(self.source.read_bytes())
        # Lose generation 4's marker, with the previous generation still readable.
        # 第 4 代标记丢失，即使前一代仍完整也不能回退。
        torn[journal._PAGE:2 * journal._PAGE] = bytes(journal._PAGE)
        for raw in (torn, journal.blank(), agent_store.blank()):
            self.source.write_bytes(raw)
            with self.assertRaises(ValueError):
                upgrade.migrate(self.source, self.target)
            self.assertEqual(self.source.read_bytes(), raw)
            self.assertEqual(self.load(), {})

    def test_cli_only_prints_counts(self):
        self.home()
        self.target.unlink()
        with patch("sys.stdout", new_callable=StringIO) as output:
            upgrade.main([str(self.source), str(self.target), "--fresh"])
        self.assertEqual(json.loads(output.getvalue()), dict(source="home-v1", files=7,
                                                             projected=4, archived=3, tasks=1))
        self.assertEqual(self.target.stat().st_mode & 0o077, 0)

    def test_boot_pin_new_target_only(self):
        from ..standalone import play_agent

        self.agent()
        pin = "f" * 64
        with self.assertRaises(ValueError):
            upgrade.migrate(self.source, self.target, image_sha256=pin)
        self.target.unlink()
        with self.assertRaises(ValueError):
            upgrade.migrate(self.source, self.target, fresh=True, image_sha256="x" * 64)
        self.assertFalse(self.target.exists())
        session = self.source.parent / "session"
        session.mkdir(mode=0o700)
        target = session / "agent.img"
        upgrade.migrate(self.source, target, fresh=True, image_sha256=pin)
        self.assertEqual(os.getxattr(target, "user.paos-agent"), pin.encode())
        self.assertNotIn("user.paos-agent", os.listxattr(self.source))
        # Run the launcher's disk admission checks only. / 只运行启动器的卷准入检查。
        with ExitStack() as stack:
            fd = play_agent._disk(stack, session, pin, False)
            self.assertEqual(agent_store._read(fd)[3]["schema"], "domain.1")

    def test_failed_import_does_not_pin_boot_image(self):
        from . import domain_service

        self.agent()
        pin = "b" * 64
        for stage in ("prepared", "committed"):
            def cut(point):
                if point == stage:
                    raise OSError("interrupted")

            target = self.source.with_name(stage)
            with self.assertRaises(OSError):
                upgrade.migrate(self.source, target, fresh=True, image_sha256=pin, hook=cut)
            self.assertNotIn("user.paos-agent", os.listxattr(target))
        for method, attr, fault in ((agent_store.Store, "load", [{}, {"changed": True}]),
                                    (domain_service, "validate", [None, ValueError("bad readback")])):
            target = self.source.with_name(attr)
            with patch.object(method, attr, side_effect=fault), self.assertRaises(ValueError):
                upgrade.migrate(self.source, target, fresh=True, image_sha256=pin)
            self.assertNotIn("user.paos-agent", os.listxattr(target))

    def test_pin_sync_error_removes_binding(self):
        self.agent()
        target = self.source.with_name("sync")
        sync = os.fsync

        def fail_pin(fd):
            if "user.paos-agent" in os.listxattr(fd):
                self.assertEqual(agent_store._read(fd)[3]["schema"], "domain.1")
                raise OSError("pin sync failure")
            return sync(fd)

        with patch.object(os, "fsync", fail_pin), self.assertRaisesRegex(OSError, "pin sync"):
            upgrade.migrate(self.source, target, fresh=True, image_sha256="f" * 64)
        self.assertNotIn("user.paos-agent", os.listxattr(target))

    def test_enospc_and_lost_ack(self):
        self.agent()
        original = self.source.read_bytes()
        with patch.object(os, "pwrite", side_effect=OSError(errno.ENOSPC, "full")):
            with self.assertRaises(OSError) as caught:
                upgrade.migrate(self.source, self.target)
            self.assertEqual(caught.exception.errno, errno.ENOSPC)
        self.assertEqual(self.load(), {})
        for stage in ("prepared", "committed"):
            def cut(point):
                if point == stage:
                    raise OSError("interrupted")

            self.target.write_bytes(agent_store.blank())
            with self.assertRaises(OSError):
                upgrade.migrate(self.source, self.target, hook=cut)
            self.assertEqual(self.source.read_bytes(), original)
            with agent_store.Store(self.source) as old:
                self.assertEqual(old.load(), _agent())
            if stage == "prepared":
                with self.assertRaises(ValueError):
                    self.load()
            else:
                self.assertEqual(self.load()["legacy"]["snapshot"], _agent())
            with self.assertRaises(ValueError):
                upgrade.migrate(self.source, self.target)
