"""Local delegation, publication failures and cold boots.
本机委托、发布失败及冷启动。所有数据均为临时合成样本。
"""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from ..assistant import core
from . import agent_channel, agent_core, agent_service, agent_store


FILE = dict(op="task.create", cap="file.inspect", name="note")
PROTECT = dict(FILE, cap="file.protect")
PROTECTED = dict(op="file.protected")
UNPROTECT = dict(op="file.unprotect", name="note")
MEM = dict(op="task.create", cap="memory.read")
PUT = dict(op="file.put", name="note", text="test data")


def task(verb, n=1):
    return dict(op="task." + verb, id=n)


class Volume:
    """Inject faults on either side of publication. / 模拟发布前后丢失确认。"""
    def __init__(self):
        self.data = {}
        self.cut = None
        self.published = False

    def load(self):
        return deepcopy(self.data)

    def save(self, state):
        cut = self.cut and state["tasks"][0]["status"] == self.cut
        if not cut or self.published:
            self.data = deepcopy(state)
        if cut:
            raise OSError("interrupted")


class Delegation(unittest.TestCase):
    def setUp(self):
        self.store = Volume()
        self.core = Mock(healthy=True)
        self.core.execute.side_effect = lambda n, cap, read: read()
        self.service = agent_service.Service(self.store, self.core)
        self.user = self.service.user
        # Keep both allowlist checks. The Rust test below runs the real child.
        # 保留双向白名单核验，后面的 Rust 联验启动真实子进程。
        self.enterContext(patch.object(agent_channel, "_exchange", lambda frame: b"AG1 " + frame))

    def approved(self):
        self.assertTrue(self.user(PUT)["ok"])
        self.assertEqual(self.user(FILE)["data"]["status"], "draft")
        self.assertEqual(self.user(task("approve"))["data"]["status"], "approved")

    def test_authority_and_receipts(self):
        self.assertFalse(self.user(FILE)["ok"])
        self.user(PUT)
        self.assertEqual(self.user(dict(op="file.list"))["data"], ["note"])
        self.assertEqual(self.user(FILE)["data"]["id"], 1)
        for request in (None, {}, {"op": 1}, dict(task("approve"), actor="operator"),
                        dict(task("approve"), owner=True), dict(PUT, agent="operator")):
            self.assertEqual(self.user(request)["error"], "invalid")
        for request in (task("approve"), task("revoke"), task("run"), PUT, dict(op="file.list"),
                        dict(op="grant"), dict(op="task.create", cap="file.delete"),
                        dict(FILE, actor="operator"), dict(task("run"), owner=True)):
            self.assertFalse(self.service.agent(request)["ok"])
        self.core.approve.assert_not_called()
        self.assertFalse(self.user(task("receipt"))["ok"])
        self.assertTrue(self.user(task("approve"))["ok"])
        self.assertFalse(self.user(task("approve"))["ok"])
        self.assertFalse(self.service.agent(dict(task("run"), id=True))["ok"])
        self.core.execute.assert_not_called()
        receipt = self.user(task("run"))
        self.assertEqual(receipt["data"]["result"], 9)
        self.assertEqual(receipt, self.user(task("receipt")))
        self.assertEqual(receipt, self.user(task("show")))
        for verb in ("run", "approve", "revoke"):
            self.assertFalse(self.user(task(verb))["ok"])
        self.core.execute.assert_called_once()
        self.assertNotIn(PUT["text"], repr(self.user(dict(op="task.list"))))

    def test_discovery_and_dead_core(self):
        services = self.user(dict(op="service.list"))["data"]
        self.assertEqual({s["cap"] for s in services}, {"memory.read", "file.inspect", "file.protect"})
        self.assertTrue(all(s["approval"] == "once" and s["outbound"] is False for s in services))
        self.core.healthy = False
        self.assertEqual(self.user(dict(op="system.status"))["error"], "unavailable")
        self.assertFalse(self.user(MEM)["ok"])

    def test_concurrent_consumption(self):
        self.approved()
        with ThreadPoolExecutor(max_workers=4) as pool:
            replies = list(pool.map(self.user, [task("run") for _ in range(8)]))
        self.assertEqual(sum(reply["ok"] for reply in replies), 1)
        self.core.execute.assert_called_once()

    def test_protection_requires_owner_approval_and_owner_release(self):
        self.assertFalse(self.user(PROTECT)["ok"])
        self.user(PUT)
        self.assertEqual(self.user(PROTECTED)["data"], [])
        self.assertEqual(self.user(PROTECT)["data"]["status"], "draft")
        self.assertFalse(self.user(PROTECT)["ok"])
        self.assertFalse(self.user(task("run"))["ok"])
        self.assertFalse(self.service.agent(task("approve"))["ok"])
        self.assertTrue(self.user(task("approve"))["ok"])
        self.assertFalse(self.user(PROTECT)["ok"])
        self.assertEqual(self.user(PROTECTED)["data"], [])
        self.assertEqual(self.user(task("run"))["data"]["result"], 1)
        self.assertFalse(self.user(PROTECT)["ok"])
        for req in (PROTECTED, UNPROTECT, dict(UNPROTECT, owner=True), PUT):
            self.assertFalse(self.service.agent(req)["ok"])
        self.assertFalse(self.user(dict(UNPROTECT, actor="operator"))["ok"])
        self.assertFalse(self.user(PUT)["ok"])
        self.assertFalse(self.user(dict(PUT, text="modified"))["ok"])
        self.assertTrue(self.user(dict(PUT, name="other"))["ok"])
        self.assertEqual(self.store.data["files"]["note"], dict(text=PUT["text"], version=1))
        self.assertEqual(self.user(PROTECTED)["data"], ["note"])
        self.assertIs(self.user(UNPROTECT)["data"], True)
        self.assertEqual(self.user(PROTECTED)["data"], [])
        self.assertEqual(self.user(PUT)["data"]["version"], 2)
        self.assertFalse(self.user(task("run"))["ok"])
        self.assertEqual(self.user(task("receipt"))["data"]["result"], 1)
        self.assertTrue(self.user(PROTECT)["ok"])

    def test_overwrite_before_protection_revokes_grant(self):
        self.user(PUT)
        self.user(PROTECT)
        self.user(task("approve"))
        self.assertTrue(self.user(PUT)["ok"])
        self.core.revoke.assert_called_once_with(1, "file.protect")
        self.assertFalse(self.user(task("run"))["ok"])
        self.assertEqual(self.user(PROTECTED)["data"], [])
        self.assertTrue(self.user(PROTECT)["ok"])

    def test_protection_and_receipt_publish_together(self):
        # After lost acknowledgement, inspect once without replaying the operation.
        # 确认丢失后只查询恢复状态，不重放保护操作。
        for published in (False, True):
            with self.subTest(published=published):
                store, runtime = Volume(), Mock(healthy=True)
                runtime.execute.side_effect = lambda n, cap, read: read()
                service = agent_service.Service(store, runtime)
                for req in (PUT, PROTECT, task("approve")):
                    self.assertTrue(service.user(req)["ok"])
                store.cut, store.published = "done", published
                self.assertEqual(service.user(task("run"))["error"], "uncertain")
                self.assertEqual(service.user(PROTECTED)["error"], "unavailable")
                restored = agent_service.Service(store, Mock(healthy=True))
                self.assertEqual(restored.user(PROTECTED)["data"], ["note"] if published else [])
                status = restored.user(task("show"))["data"]["status"]
                self.assertEqual(status, "done" if published else "uncertain")
                self.assertFalse(restored.user(task("run"))["ok"])
                restored.core.approve.assert_not_called()
                restored.core.execute.assert_not_called()

    def test_interrupted_release_does_not_change_receipt(self):
        for req in (PUT, PROTECT, task("approve"), task("run")):
            self.assertTrue(self.user(req)["ok"])
        receipt = self.user(task("receipt"))
        for published in (False, True):
            store = deepcopy(self.store)
            store.cut, store.published = "done", published
            service = agent_service.Service(store, Mock(healthy=True))
            self.assertEqual(service.user(UNPROTECT)["error"], "uncertain")
            self.assertFalse(service.user(PUT)["ok"])
            restored = agent_service.Service(store, Mock(healthy=True))
            self.assertEqual(restored.user(PROTECTED)["data"], [] if published else ["note"])
            self.assertEqual(restored.user(task("receipt")), receipt)
            self.assertFalse(restored.user(task("run"))["ok"])

    def test_invalid_protection_state_rejected(self):
        for req in (PUT, PROTECT, task("approve"), task("run")):
            self.assertTrue(self.user(req)["ok"])
        for value in ("note", [True], ["missing"], ["note", "note"]):
            state = self.store.load()
            state["protected"] = value
            with self.assertRaises(ValueError):
                agent_service.validate(state)
        for result in (True, 0, 2):
            state = self.store.load()
            state["tasks"][0]["result"] = result
            with self.assertRaises(ValueError):
                agent_service.validate(state)
        state = self.store.load()
        state["files"]["note"]["version"] += 1
        with self.assertRaises(ValueError):
            agent_service.validate(state)
        state = self.store.load()
        state["tasks"].append(dict(state["tasks"][0], id=2, status="draft", result=None))
        state["versions"].append(1)
        with self.assertRaises(ValueError):
            agent_service.validate(state)
        state["protected"] = []
        state["tasks"][0].update(status="approved", result=None)
        with self.assertRaises(ValueError):
            agent_service.validate(state)

    def test_zero_memory_and_file_receipt_limits(self):
        self.approved()
        self.user(task("run"))
        for result in (False, 0, 8, 81):
            state = self.store.load()
            state["tasks"][0]["result"] = result
            with self.assertRaises(ValueError):
                agent_service.validate(state)
        self.user(MEM)
        self.user(task("approve", 2))
        with patch.object(agent_service, "memory", return_value=(16, 0)):
            self.assertEqual(self.user(task("run", 2))["data"]["result"], 0)
        restored = agent_service.Service(self.store, Mock(healthy=True))
        self.assertEqual(restored.user(task("receipt", 2))["data"]["result"], 0)

    def test_overwrite_revokes_active_versions_even_for_same_text(self):
        self.approved()
        self.user(FILE)
        self.user(MEM)
        self.user(task("approve", 3))
        self.assertEqual(self.user(PUT)["data"]["version"], 2)
        self.core.revoke.assert_called_once_with(1, "file.inspect")
        restored = agent_service.Service(self.store, Mock(healthy=True))
        restored.core.approve.assert_called_once_with(3, "memory.read")
        for n in (1, 2):
            self.assertEqual(restored.user(task("show", n))["data"]["status"], "revoked")
            self.assertFalse(restored.user(task("run", n))["ok"])
            self.assertFalse(restored.user(task("approve", n))["ok"])
        self.assertTrue(restored.user(task("revoke", 3))["ok"])
        restored.core.execute.assert_not_called()

    def test_capacity_preserves_history(self):
        for name, text in (("", "x"), ("../file", "x"), ("note", ""), ("note", "x"*81),
                           ("note", "\n"), ("note", "文")):
            self.assertFalse(self.user(dict(PUT, name=name, text=text))["ok"])
        for n in range(32):
            self.assertTrue(self.user(dict(PUT, name=f"f{n}", text="x"*80))["ok"])
        self.assertEqual(self.user(PUT)["error"], "full")
        self.assertTrue(self.user(dict(PUT, name="f0"))["ok"])
        for n in range(1, 129):
            self.assertEqual(self.user(MEM)["data"]["id"], n)
        self.assertEqual(self.user(MEM)["error"], "full")
        self.assertTrue(self.user(task("approve", 128))["ok"])
        with patch.object(agent_service, "memory", return_value=(256, 64)):
            self.assertEqual(self.user(task("run", 128))["data"]["result"], 64)
        restored = agent_service.Service(self.store, Mock(healthy=True))
        self.assertEqual(restored.user(dict(op="system.status"))["data"]["tasks"], 128)
        self.assertEqual(restored.user(task("receipt", 128))["data"]["result"], 64)
        self.assertEqual(restored.user(MEM)["error"], "full")

    def test_each_commit_boundary(self):
        for status, published, expected, calls in (
                ("uncertain", False, "approved", 0), ("uncertain", True, "uncertain", 0),
                ("done", False, "uncertain", 1), ("done", True, "done", 1)):
            with self.subTest(status=status, published=published):
                store, runtime = Volume(), Mock(healthy=True)
                runtime.execute.return_value = 9
                service = agent_service.Service(store, runtime)
                for request in (PUT, FILE, task("approve")):
                    self.assertTrue(service.user(request)["ok"])
                store.cut, store.published = status, published
                self.assertEqual(service.user(task("run"))["error"], "uncertain")
                self.assertEqual(service.user(task("run"))["error"], "unavailable")
                self.assertEqual(runtime.execute.call_count, calls)
                restored = agent_service.Service(store, Mock(healthy=True))
                self.assertEqual(restored.user(task("show"))["data"]["status"], expected)
                if expected == "approved":
                    restored.core.approve.assert_called_once_with(1, "file.inspect")
                else:
                    restored.core.approve.assert_not_called()
                    self.assertFalse(restored.user(task("run"))["ok"])
                    restored.core.execute.assert_not_called()

    def test_core_failure_after_intent_is_not_replayed(self):
        self.approved()

        def lose(*args):
            self.assertEqual(self.store.data["tasks"][0]["status"], "uncertain")
            return None

        self.core.execute.side_effect = lose
        self.assertEqual(self.user(task("run"))["error"], "uncertain")
        restored = agent_service.Service(self.store, Mock(healthy=True))
        for verb in ("receipt", "run", "approve", "revoke"):
            self.assertFalse(restored.user(task(verb))["ok"])
        self.assertEqual(restored.user(task("show"))["data"]["status"], "uncertain")
        restored.core.execute.assert_not_called()

    def test_corruption_checked_before_regrant(self):
        self.approved()
        self.user(MEM)
        original = self.store.load()
        for change in (dict(id=True), dict(id=1), dict(status="done", result=False),
                       dict(name="note"), dict(cap="other"), dict(extra=1)):
            self.store.data = deepcopy(original)
            self.store.data["tasks"][1].update(change)
            runtime = Mock(healthy=True)
            with self.assertRaises(ValueError):
                agent_service.Service(self.store, runtime)
            runtime.approve.assert_not_called()
        self.store.data = original
        self.store.data["files"]["note"]["version"] += 1
        with self.assertRaises(ValueError):
            agent_service.Service(self.store, Mock(healthy=True))

    def test_core_denials_stop_mutations(self):
        self.user(MEM)
        self.core.approve.return_value = False
        self.assertFalse(self.user(task("approve"))["ok"])
        self.assertEqual(self.user(task("approve"))["error"], "unavailable")
        restored = agent_service.Service(self.store, Mock(healthy=True))
        self.assertTrue(restored.user(task("approve"))["ok"])
        with self.assertRaises(ValueError):
            agent_service.Service(self.store, self.core)
        restored.core.revoke.return_value = False
        self.assertFalse(restored.user(task("revoke"))["ok"])
        self.assertEqual(restored.user(task("run"))["error"], "unavailable")
        restored.core.execute.assert_not_called()


@unittest.skipUnless(sys.platform == "linux" and os.getenv("PAOS_CORE_CLI"), "Linux + Rust Core")
class ColdBoot(unittest.TestCase):
    def test_protection_survives_core_restart_and_release(self):
        self.enterContext(patch.object(core, "CLI", os.environ["PAOS_CORE_CLI"]))
        root = Path(self.enterContext(TemporaryDirectory()))
        path = root / "agent.img"
        path.write_bytes(agent_store.blank())
        with agent_store.Store(path) as store, agent_core.Runtime(root) as runtime:
            user = agent_service.Service(store, runtime).user
            for req in (PUT, PROTECT, task("approve")):
                self.assertTrue(user(req)["ok"])
        with agent_store.Store(path) as store, agent_core.Runtime(root) as runtime:
            user = agent_service.Service(store, runtime).user
            self.assertEqual(user(task("run"))["data"]["result"], 1)
        with agent_store.Store(path) as store, agent_core.Runtime(root) as runtime:
            service = agent_service.Service(store, runtime)
            self.assertFalse(service.agent(UNPROTECT)["ok"])
            self.assertFalse(service.agent(PROTECTED)["ok"])
            self.assertEqual(service.user(PROTECTED)["data"], ["note"])
            self.assertFalse(service.user(PUT)["ok"])
            self.assertIs(service.user(UNPROTECT)["data"], True)
        with agent_store.Store(path) as store, agent_core.Runtime(root) as runtime:
            user = agent_service.Service(store, runtime).user
            self.assertEqual(user(PROTECTED)["data"], [])
            self.assertFalse(user(task("run"))["ok"])
            self.assertEqual(user(PUT)["data"]["version"], 2)

    def test_lost_publication_acknowledgement(self):
        self.enterContext(patch.object(core, "CLI", os.environ["PAOS_CORE_CLI"]))
        root = Path(self.enterContext(TemporaryDirectory()))
        path = root / "agent.img"
        path.write_bytes(agent_store.blank())
        with agent_store.Store(path) as store, agent_core.Runtime(root) as runtime:
            user = agent_service.Service(store, runtime).user
            for req in (PUT, FILE, task("approve")):
                self.assertTrue(user(req)["ok"])

        def lose_ack(stage):
            if stage == "committed":
                raise OSError("lost acknowledgement")

        with agent_store.Store(path, lose_ack) as store, agent_core.Runtime(root) as runtime:
            user = agent_service.Service(store, runtime).user
            self.assertEqual(user(task("run"))["error"], "uncertain")
        with agent_store.Store(path) as store, agent_core.Runtime(root) as runtime:
            user = agent_service.Service(store, runtime).user
            self.assertEqual(user(task("show"))["data"]["status"], "uncertain")
            for verb in ("run", "approve", "receipt"):
                self.assertFalse(user(task(verb))["ok"])

    def test_real_core_agent_and_volume(self):
        self.enterContext(patch.object(core, "CLI", os.environ["PAOS_CORE_CLI"]))
        root = Path(self.enterContext(TemporaryDirectory()))
        path = root / "agent.img"
        path.write_bytes(agent_store.blank())
        with agent_store.Store(path) as store, agent_core.Runtime(root) as runtime:
            service = agent_service.Service(store, runtime)
            for req in (PUT, FILE, MEM, FILE, task("approve"), task("approve", 2),
                        task("approve", 3), task("revoke", 3)):
                self.assertTrue(service.user(req)["ok"])
            self.assertFalse(service.agent(task("approve"))["ok"])
            self.assertFalse(service.user(task("run", 3))["ok"])
        self.assertEqual(list(root.iterdir()), [path])
        with agent_store.Store(path) as store, agent_core.Runtime(root) as runtime:
            user = agent_service.Service(store, runtime).user
            self.assertEqual(user(task("run"))["data"]["result"], 9)
            self.assertGreater(user(task("run", 2))["data"]["result"], 0)
            self.assertTrue(user(dict(PUT, text="new"))["ok"])
            saved = user(dict(op="task.list"))
        with agent_store.Store(path) as store, agent_core.Runtime(root) as runtime:
            user = agent_service.Service(store, runtime).user
            self.assertEqual(user(dict(op="task.list")), saved)
            self.assertEqual(user(task("receipt"))["data"]["result"], 9)
            for n in (1, 2, 3):
                self.assertFalse(user(task("run", n))["ok"])
