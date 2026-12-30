"""Linux owner events and one-shot authority across real Core restarts.
在 Linux 真实核心重启前后核验所有者事件与一次性授权。
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from copy import deepcopy
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from ..assistant import core
from . import agent_core, agent_store, domain_identity, domain_service, event_memory


class ObservationCodec(unittest.TestCase):
    """Exercise snapshots without requiring a Linux VM or Rust Core."""

    def setUp(self):
        self.clock = self.enterContext(patch.object(domain_identity, "_now", return_value=1000))
        self.state = domain_service.new_state()
        self.state["base"]["files"]["note"] = dict(version=1, text="first")
        self.restore()
        self.command("set", goal="survey")

    def restore(self):
        self.state = deepcopy(self.state)
        domain_service.validate(self.state)
        self.memory = event_memory.Memory(SimpleNamespace(
            domain=self.state, identity=self.state["identity"], state=self.state["base"],
            _wake=Mock(), _save=Mock(side_effect=lambda: domain_service.validate(self.state))))

    def command(self, action, **kwargs):
        result = self.memory.command(dict(op="memory." + action, actor="alpha", name="note", **kwargs))
        self.assertTrue(result["ok"], action)
        return result["data"]

    def test_schedule_snapshot_expiry_and_rollback_stop(self):
        reply = self.command("schedule", every=86400, until=1001)
        self.memory.tick()
        self.assertEqual(self.memory.next_due(), 1002)
        self.assertIsNone(reply["schedule"]["last"])
        self.assertEqual(reply["observations"], [])
        self.clock.return_value = 999
        self.assertEqual(self.command("stop")["stopped"], 1000)
        self.restore()
        self.assertIsNone(self.memory.next_due())
        self.assertEqual(self.command("show")["count"], 1)

    def test_resume_after_expiry_never_samples(self):
        self.command("schedule", every=1, until=1010)
        self.command("pause")
        self.restore()
        self.assertIsNone(self.memory.next_due())
        self.clock.return_value = 1011
        self.command("resume")
        self.memory.tick()
        self.restore()
        self.assertIsNone(self.memory.next_due())
        self.assertEqual(self.command("show")["count"], 0)

    def test_repeated_caps_survive_reload(self):
        for start in (0, 16, 24):
            self.command("schedule", every=1, until=1100)
            self.restore()
            for _ in range(8 if start else 16):
                self.memory.tick()
                self.clock.return_value += 1
            self.assertIsNone(self.memory.next_due())
            self.restore()
            view = self.command("show")
            self.assertEqual(view["count"], self.clock.return_value - 1000)
            self.assertEqual(len(view["observations"]), 16)

    def test_reject_invalid_history(self):
        self.command("schedule", every=1, until=1010)
        self.memory.tick()
        for update in (dict(observations=None), dict(count=2**63), dict(count=2),
                       dict(observations=[dict(at=1000, version=1, bytes=4)]),
                       dict(observations=[dict(at=1001, version=1, bytes=5)]),
                       dict(schedule=dict(every=1, until=605801, last=1000)),
                       dict(schedule=dict(every=1, until=1010, last=999)),
                       dict(changes=[dict(at=1000, every=1, count=2)])):
            with self.subTest(update=update), self.assertRaises(ValueError):
                forged = deepcopy(self.state)
                forged["memories"][0].update(update)
                domain_service.validate(forged)

    def test_failed_second_sample_never_saves_partial_tick(self):
        self.command("schedule", every=1, until=1010)
        self.memory.command(dict(op="memory.set", actor="beta", name="note", goal="survey"))
        self.memory.command(dict(op="memory.schedule", actor="beta", name="note", every=1, until=1010))
        self.memory.rows[1]["count"] = None  # inject a fault during the second update
        self.memory.d._save.reset_mock()
        with self.assertRaises(TypeError):
            self.memory.tick()
        self.memory.d._save.assert_not_called()


@unittest.skipUnless(sys.platform == "linux" and os.getenv("PAOS_CORE_CLI"), "Linux + Rust Core")
class MemoryDomain(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(core, "CLI", os.environ["PAOS_CORE_CLI"]))
        self.clock = self.enterContext(patch.object(domain_identity, "_now", return_value=1000))
        # Deterministic tests drive ticks through operator commands only.
        # 确定性测试仅由操作员命令驱动 tick，常驻用例另行启动计时线程。
        self.enterContext(patch.object(domain_service, "Thread"))
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.path = self.root / "domain.img"
        self.path.write_bytes(agent_store.blank())
        self.scope = dict(actor="alpha", name="note")
        self.calls = []

    @contextmanager
    def boot(self, goal=None):
        with agent_store.Store(self.path) as store, agent_core.Runtime(self.root) as runtime:
            execute = runtime.execute

            def trace(n, cap, read):
                self.calls.append((n, cap))
                return execute(n, cap, read)

            runtime.execute = trace
            self.d = domain_service.Domain(store, runtime)
            try:
                if goal:
                    self.put("first")
                    self.ask("memory.set", **self.scope, goal=goal)
                yield
            finally:
                self.d.close()

    def ask(self, op, **fields):
        reply = self.d.user(dict(op=op, **fields))
        self.assertIs(reply["ok"], True, (op, reply))
        return reply["data"]

    def deny(self, op, **fields):
        self.assertEqual(self.d.user(dict(op=op, **fields)), dict(ok=False, error="denied"))

    def put(self, text):
        return self.ask("file.put", name="note", text=text)

    def grant(self, cap="memory.read", actor="alpha"):
        name = "" if cap == "memory.read" else "note"
        return self.ask("grant.issue", cap=cap, name=name, actor=actor, seconds=60, uses=2)["id"]

    def arm(self):
        gid = self.grant()
        self.ask("memory.arm", **self.scope, grant=gid)
        return gid

    def test_owner_only_exact_scope(self):
        with self.boot("survey"):
            original = self.ask("memory.show", **self.scope)
            for op, fields in (("list", {}), ("show", self.scope), ("pause", self.scope),
                               ("resume", self.scope), ("forget", self.scope),
                               ("set", dict(self.scope, goal="audit")),
                               ("arm", dict(self.scope, grant=1)),
                               ("suggest", dict(self.scope, version=1, label="recheck"))):
                req = dict(op="memory." + op, **fields)
                self.assertFalse(self.d.as_agent("alpha", req)["ok"])
                self.deny(**req, extra=True)
            self.deny("memory.show", actor="beta", name="note")
            for fields in (dict(name="absent"), dict(actor="user"), dict(actor=[]),
                           dict(name="../note"), dict(name=True), dict(goal="upload")):
                self.deny("memory.set", **(dict(self.scope, goal="audit") | fields))
            self.assertEqual(self.ask("memory.show", **self.scope), original)
            self.assertEqual(self.ask("task.list"), [])

    def test_armed_grant_is_not_restored(self):
        with self.boot("audit"):
            self.arm()
            self.assertEqual(self.ask("goal.list"), [])
        with self.boot():
            self.put("second")
            self.assertEqual(self.ask("goal.show", id=1)["status"], "preview")
            self.assertEqual(self.ask("task.list"), [])
            self.assertEqual(self.ask("grant.list")[0]["remaining"], 2)

    def test_paused_watch_is_quiet_and_resume_needs_new_arm(self):
        with self.boot("survey"):
            self.arm()
            self.ask("memory.pause", **self.scope)
            self.put("second")
            self.assertEqual(self.ask("goal.list"), [])
            self.ask("memory.resume", **self.scope)
            self.assertEqual(self.ask("goal.list"), [])
            self.put("third")
            self.assertEqual(self.ask("goal.show", id=1)["version"], 3)
            self.assertEqual(self.ask("task.list"), [])
            self.assertEqual(self.ask("grant.list")[0]["remaining"], 2)

    def test_competing_writes_share_only_one_authorized_read(self):
        with self.boot("audit"), ThreadPoolExecutor(max_workers=2) as pool:
            self.arm()
            self.ask("file.put", name="other", text="no trigger")
            self.assertEqual(self.ask("goal.list"), [])
            list(pool.map(self.put, ["second", "third"]))
            self.assertEqual(self.calls, [(1, "memory.read")])
            self.assertEqual(self.ask("grant.list")[0]["remaining"], 1)
            self.assertEqual(len(self.ask("goal.list")), 1)
            self.assertEqual(self.ask("goal.show", id=1)["tasks"], [1])

    def test_armed_grants_are_rechecked_before_debit(self):
        with self.boot("audit"):
            for gid in (True, 1.0, 0, "1", [], self.grant(actor="beta"), self.grant("file.inspect")):
                self.deny("memory.arm", **self.scope, grant=gid)
            self.ask("grant.revoke", id=self.arm())
            self.put("second")
            self.assertEqual(self.ask("task.list"), [])
            self.assertEqual([g["remaining"] for g in self.ask("grant.list")], [2, 2, 2])

    def test_expired_arm_cannot_execute(self):
        with self.boot("audit"):
            self.arm()
            self.clock.return_value = 1060
            self.put("second")
            self.assertEqual(self.ask("task.list"), [])
            self.assertEqual(self.ask("grant.list")[0]["remaining"], 2)

    def test_identity_rotation_prevents_inherited_trigger(self):
        with self.boot("survey"):
            self.arm()
            self.ask("identity.rotate", actor="alpha")
            self.put("second")
            self.assertEqual(self.ask("goal.list"), [])
            self.assertEqual(self.ask("task.list"), [])
            self.assertTrue(self.ask("grant.list")[0]["revoked"])

    def test_lost_intent_ack_never_replays(self):
        with self.boot("survey"):
            self.arm()
            save = self.d.store.save

            def lose_ack(snapshot):
                save(snapshot)
                if snapshot["base"]["tasks"] and snapshot["base"]["tasks"][0]["status"] == "uncertain":
                    raise OSError("lost acknowledgement")

            with patch.object(self.d.store, "save", lose_ack):
                reply = self.d.user(dict(op="file.put", name="note", text="second"))
                self.assertEqual(reply, dict(ok=False, error="uncertain"))
        with self.boot():
            self.assertEqual(self.ask("goal.show", id=1)["status"], "uncertain")
            self.assertEqual(self.ask("grant.list")[0]["remaining"], 1)
            self.deny("goal.step", id=1, grant=1)
            self.put("third")
            self.assertEqual(self.calls, [])

    def test_suggestion_is_read_only_then_forget_preserves_existing_receipts(self):
        with self.boot("survey"):
            expected = dict(self.scope, goal="survey", epoch=1, enabled=True, version=1, goal_id=None, armed=False,
                            schedule=None, count=0, review=False, observations=[], changes=[], stopped=None)
            self.assertEqual(self.ask("memory.list"), [expected])
            self.arm()
            self.assertEqual(self.ask("memory.show", **self.scope), dict(expected, armed=True))
            self.assertEqual(self.put("second"), dict(name="note", version=2))
            self.assertEqual(self.ask("memory.show", **self.scope), dict(expected, version=2, goal_id=1))
            receipt = self.ask("task.receipt", id=1)
            self.ask("goal.step", id=1, grant=self.grant("file.inspect"))
            self.put("third")
            self.assertEqual(self.ask("memory.show", **self.scope), dict(expected, version=3, goal_id=1))
            before = deepcopy(self.d.domain)
            for label in ("recheck", "stop"):
                self.assertEqual(self.ask("memory.suggest", **self.scope, version=3, label=label),
                                 dict(label=label, goal_id=1, version=3,
                                      remaining=["file.inspect", "file.protect"] if label == "recheck" else []))
            for label in ("run", "recheck\nquit", True, []):
                self.deny("memory.suggest", **self.scope, version=3, label=label)
            for version in (1, 2, 4, 3.0, True):
                self.deny("memory.suggest", **self.scope, version=version, label="recheck")
            self.assertEqual(self.d.domain, before)
        with self.boot():
            self.assertEqual(self.ask("memory.show", **self.scope), dict(expected, version=3, goal_id=1))
            row = self.ask("goal.replan", id=1, version=3)
            self.assertEqual((row["tasks"], row["superseded"]), ([1], [2]))
            self.deny("goal.step", id=1, grant=2)
            self.assertIs(self.ask("memory.forget", **self.scope), True)
            self.assertNotIn("memories", self.d.domain)
        with self.boot():
            self.deny("memory.show", **self.scope)
            self.assertEqual(self.ask("memory.list"), [])
            self.put("fourth")
            self.assertEqual(self.ask("goal.list"), [row])
            self.assertEqual(self.ask("task.receipt", id=1), receipt)
            self.assertEqual(self.calls, [(1, "memory.read"), (2, "file.inspect")])

    def test_memory_validation_rejects_invented_authority_and_forged_references(self):
        with self.boot("audit"):
            self.put("second")
            for update in (dict(armed=True), dict(grant=1), dict(enabled=1), dict(actor="beta"),
                           dict(epoch=True), dict(goal_id=True), dict(goal_id=2), dict(version=1),
                           dict(version=True), dict(version=3)):
                forged = deepcopy(self.d.domain)
                forged["memories"][0].update(update)
                with self.assertRaises(ValueError):
                    domain_service.validate(forged)
            forged = deepcopy(self.d.domain)
            forged["memories"] *= 2
            with self.assertRaises(ValueError):
                domain_service.validate(forged)

    def test_recreated_watch_never_recovers_a_forgotten_arm(self):
        with self.boot("survey"):
            self.arm()
            self.ask("memory.forget", **self.scope)
            self.put("second")
            self.assertEqual(self.ask("goal.list"), [])
            self.ask("memory.set", **self.scope, goal="audit")
            self.put("third")
            self.assertEqual(self.ask("goal.show", id=1)["status"], "preview")
            self.assertEqual(self.ask("grant.list")[0]["remaining"], 2)
            self.assertEqual(self.calls, [])

    def test_lost_file_commit_ack_never_dispatches_delayed_arm(self):
        with self.boot("survey"):
            self.arm()
            save = self.d.store.save

            def lose_ack(snapshot):
                save(snapshot)
                if snapshot["base"]["files"]["note"]["version"] == 2:
                    raise OSError("lost edit acknowledgement")

            with patch.object(self.d.store, "save", lose_ack):
                reply = self.d.user(dict(op="file.put", name="note", text="second"))
                self.assertEqual(reply, dict(ok=False, error="uncertain"))
        with self.boot():
            watch = self.ask("memory.show", **self.scope)
            self.assertEqual((watch["version"], watch["goal_id"], watch["armed"]), (2, 1, False))
            self.assertEqual(self.ask("goal.show", id=1)["status"], "preview")
            self.assertEqual(self.ask("grant.list")[0]["remaining"], 2)
            self.assertEqual(self.calls, [])

    def test_capacity_does_not_evict_preferences_or_drop_writes(self):
        with self.boot("survey"):
            for i in range(8):
                name = "f" + str(i)
                self.ask("file.put", name=name, text="initial")
                if i < 7:
                    self.ask("memory.set", actor="alpha", goal="audit", name=name)
            expected = self.ask("memory.list")
            self.assertEqual(len(expected), 8)
            self.deny("memory.set", actor="beta", goal="audit", name="f7")
            self.assertEqual(self.ask("memory.list"), expected)
            for _ in range(32):
                self.ask("goal.submit", **self.scope, goal="audit")
            self.arm()
            self.assertEqual(self.put("capacity"), dict(name="note", version=2))
            self.assertEqual(self.ask("memory.show", **self.scope),
                             dict(expected[0], enabled=False, version=2, armed=False))
            self.assertEqual(self.ask("grant.list")[0]["remaining"], 2)
        with self.boot():
            self.assertEqual(len(self.ask("goal.list")), 32)
            self.assertEqual(self.ask("task.list"), [])
            self.assertFalse(self.ask("memory.show", **self.scope)["enabled"])

    def test_trigger_cannot_share_a_grant_or_retarget_to_a_different_action(self):
        with self.boot("audit"):
            other = dict(actor="alpha", name="next")
            self.ask("file.put", name="next", text="initial")
            self.ask("memory.set", **other, goal="survey")
            gid = self.arm()
            self.deny("memory.arm", **self.scope, grant=gid)
            self.deny("memory.arm", **other, grant=gid)
            view = self.ask("memory.set", **self.scope, goal="guard")
            self.assertFalse(view["armed"])
            self.deny("memory.arm", **self.scope, grant=gid)
            self.put("changed")
            self.assertEqual(self.ask("goal.show", id=1)["goal"], "guard")
            self.assertEqual(self.calls, [])

    def test_same_file_watches_have_separate_actors_grants_and_receipts(self):
        with self.boot("audit"):
            other = dict(actor="beta", name="note")
            self.ask("memory.set", **other, goal="survey")
            self.arm()
            self.ask("memory.arm", **other, grant=self.grant(actor="beta"))
            self.put("changed")
            self.assertEqual(self.calls, [(1, "memory.read"), (2, "memory.read")])
            for i, scope in enumerate((self.scope, other), 1):
                self.assertEqual(self.ask("memory.show", **scope)["goal_id"], i)
                self.assertEqual(self.ask("goal.show", id=i)["tasks"], [i])
                self.assertEqual(self.ask("task.access", id=i),
                                 dict(actor=scope["actor"], epoch=1, grant=i, version=None))
            self.ask("identity.rotate", actor="alpha")
            self.assertEqual([m["actor"] for m in self.ask("memory.list")], ["beta"])

    def test_schedule_bounds_and_owner_only(self):
        with self.boot("survey"):
            for every, until in ((0, 1100), (86401, 1100), (60, 1000), (60, 1000 + 604801),
                                 (60.0, 1100), (60, True), ("60", 1100), (60, 2**63)):
                self.deny("memory.schedule", **self.scope, every=every, until=until)
            request = dict(op="memory.schedule", **self.scope, every=60, until=1100)
            self.assertFalse(self.d.as_agent("alpha", request)["ok"])
            view = self.ask("memory.schedule", **self.scope, every=60, until=1100)
            self.assertEqual(view["schedule"], dict(every=60, until=1100, last=None))

    def test_tick_observes_without_authority_and_stop_persists(self):
        with self.boot("survey"):
            self.assertEqual(self.ask("task.list"), [])
            self.ask("memory.schedule", **self.scope, every=60, until=1200)
            view = self.ask("memory.show", **self.scope)
            self.assertEqual((view["count"], view["review"]), (1, False))
            self.assertEqual(view["schedule"], dict(every=60, until=1200, last=1000))
            self.assertEqual(view["observations"], [dict(at=1000, version=1, bytes=5)])
            self.clock.return_value = 1059
            self.assertEqual(self.ask("memory.show", **self.scope)["count"], 1)
            self.clock.return_value = 1120
            self.assertEqual(self.ask("memory.show", **self.scope)["count"], 2)
            self.put("second")
            self.clock.return_value = 1180
            view = self.ask("memory.show", **self.scope)
            self.assertEqual((view["count"], view["review"]), (3, True))
            stopped = self.ask("memory.stop", **self.scope)
            self.assertEqual((stopped["schedule"], stopped["stopped"], stopped["count"]), (None, 1180, 3))
            self.deny("memory.stop", **self.scope)
            self.assertEqual(self.ask("task.list"), [])
            self.assertEqual(self.ask("grant.list"), [])
        with self.boot():
            self.assertEqual(self.ask("memory.show", **self.scope), stopped)
            self.assertEqual(self.ask("task.list"), [])

    def test_policy_adjustment_records_prior_interval(self):
        with self.boot("survey"):
            self.ask("memory.schedule", **self.scope, every=60, until=1200)
            self.ask("memory.show", **self.scope)
            view = self.ask("memory.schedule", **self.scope, every=30, until=1200)
            self.assertEqual(view["changes"], [dict(at=1000, every=60, count=1)])
            self.assertEqual(view["schedule"], dict(every=30, until=1200, last=None))
            view = self.ask("memory.show", **self.scope)
            self.assertEqual((view["count"], view["schedule"]["last"]), (2, 1000))

    def test_expiry_and_cap_clear_the_schedule(self):
        with self.boot("survey"):
            self.ask("memory.schedule", **self.scope, every=60, until=1005)
            self.ask("memory.show", **self.scope)
            self.clock.return_value = 1006
            view = self.ask("memory.show", **self.scope)
            self.assertEqual((view["schedule"], view["stopped"], view["count"]), (None, None, 1))
            self.ask("memory.schedule", **self.scope, every=1, until=1200)
            for i in range(16):
                self.clock.return_value = 1006 + i
                self.ask("memory.show", **self.scope)
            view = self.ask("memory.show", **self.scope)
            self.assertEqual((view["schedule"], view["count"], len(view["observations"])), (None, 16, 16))

    def test_rotation_clears_schedule_and_validation_rejects_forgery(self):
        with self.boot("survey"):
            self.ask("memory.schedule", **self.scope, every=60, until=1200)
            self.ask("memory.show", **self.scope)
            for update in (dict(schedule=dict(every=0, until=1200, last=None)),
                           dict(schedule=dict(every=60, until=1200, last=True)),
                           dict(schedule=[]), dict(count=True), dict(count=0), dict(review=1),
                           dict(stopped=1000),
                           dict(observations=[dict(at=1000, version=1, bytes=5, extra=1)]),
                           dict(observations=[dict(at=1000, version=9, bytes=5)]),
                           dict(observations=[dict(at=1000, version=1, bytes=-1)]),
                           dict(changes=[dict(at=1000, every=60)])):
                forged = deepcopy(self.d.domain)
                forged["memories"][0].update(update)
                with self.assertRaises(ValueError):
                    domain_service.validate(forged)
            self.ask("identity.rotate", actor="alpha")
            self.assertEqual(self.ask("memory.list"), [])

    def test_reschedule_after_cap_runs_again(self):
        with self.boot("survey"):
            self.ask("memory.schedule", **self.scope, every=1, until=1200)
            for i in range(16):
                self.clock.return_value = 1000 + i
                self.ask("memory.show", **self.scope)
            view = self.ask("memory.show", **self.scope)
            self.assertEqual((view["schedule"], view["count"], len(view["observations"])), (None, 16, 16))
            view = self.ask("memory.schedule", **self.scope, every=1, until=1200)
            self.assertEqual((view["count"], len(view["observations"])), (16, 8))
            for i in range(8):
                self.clock.return_value = 1020 + i
                self.ask("memory.show", **self.scope)
            view = self.ask("memory.show", **self.scope)
            self.assertEqual((view["schedule"], view["count"], len(view["observations"])), (None, 24, 16))
            self.ask("memory.schedule", **self.scope, every=60, until=1200)
            view = self.ask("memory.show", **self.scope)
            self.assertEqual((view["schedule"]["every"], view["count"]), (60, 25))

    def test_pause_suspends_schedule_and_stop_survives_pause(self):
        with self.boot("survey"):
            self.ask("memory.schedule", **self.scope, every=60, until=1200)
            self.ask("memory.show", **self.scope)
            self.ask("memory.pause", **self.scope)
            self.clock.return_value = 1120
            view = self.ask("memory.show", **self.scope)
            self.assertEqual((view["count"], view["schedule"]["every"]), (1, 60))
            self.ask("memory.resume", **self.scope)
            view = self.ask("memory.show", **self.scope)
            self.assertEqual((view["count"], view["schedule"]["last"]), (2, 1120))
            self.ask("memory.pause", **self.scope)
            stopped = self.ask("memory.stop", **self.scope)
            self.assertEqual((stopped["schedule"], stopped["stopped"], stopped["enabled"]), (None, 1120, False))
            self.ask("memory.resume", **self.scope)
            self.assertIsNone(self.ask("memory.show", **self.scope)["schedule"])
        with self.boot():
            view = self.ask("memory.show", **self.scope)
            self.assertEqual((view["schedule"], view["stopped"], view["enabled"]), (None, 1120, True))

    def test_pre_extension_volume_still_reads_and_schedules(self):
        with self.boot("survey"):
            row = self.d.domain["memories"][0]
            for key in event_memory._EXT:
                row.pop(key)
            domain_service.validate(self.d.domain)
            self.assertNotIn("schedule", self.ask("memory.list")[0])
            view = self.ask("memory.schedule", **self.scope, every=60, until=1200)
            self.assertEqual((view["count"], view["schedule"]["every"]), (0, 60))

    def test_resident_timer_observes_without_operator_input(self):
        def real():
            return int(time.time())

        with self.boot("survey"), patch.object(domain_identity, "_now", real):
            self.ask("memory.schedule", **self.scope, every=1, until=real() + 60)
            threading.Thread(target=self.d._observe, daemon=True).start()
            time.sleep(2.5)
            view = self.ask("memory.show", **self.scope)
            self.assertGreaterEqual(view["count"], 2)
            self.assertEqual(self.ask("task.list"), [])
            self.assertEqual(self.ask("grant.list"), [])
            self.assertIsNone(self.ask("memory.stop", **self.scope)["schedule"])
        with self.boot():
            self.assertEqual(self.ask("task.list"), [])
