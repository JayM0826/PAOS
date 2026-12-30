"""Production domain timer with a controlled RTC. / 用可控时钟验证实际域定时线程。"""
from copy import deepcopy
from queue import Queue
from threading import Condition
import unittest
from unittest.mock import Mock, patch

from . import domain_identity, domain_service


class TimerTests(unittest.TestCase):
    def setUp(self):
        self.clock = self.enterContext(patch.object(domain_identity, "_now", return_value=1000))
        self.store = Mock()
        self.store.load.side_effect = lambda: deepcopy(self.saved)
        self.store.save.side_effect = self.save
        self.saved = None
        self.waits = Queue()

        class TraceCondition(Condition):
            def wait(cond, timeout=None):
                self.waits.put(timeout)
                return super().wait(timeout)

        self.enterContext(patch.object(domain_service, "Condition", TraceCondition))
        self.d = self.boot()
        self.assertIsNone(self.waits.get(timeout=3))
        self.ask("file.put", name="note", text="abc")
        self.ask("memory.set", actor="alpha", goal="survey", name="note")
        self.ask("memory.schedule", actor="alpha", name="note", every=10, until=2000)
        self.assertEqual(self.waits.get(timeout=3), 10)
        self.assertEqual(self.count(), 1)

    def boot(self):
        d = domain_service.Domain(self.store, Mock(healthy=True))
        self.addCleanup(d.close)
        return d

    def save(self, state):
        self.saved = deepcopy(state)

    def count(self):
        return self.saved["memories"][0]["count"]

    def ask(self, op, **kw):
        reply = self.d.user(dict(op=op, **kw))
        self.assertTrue(reply["ok"], reply)

    def wake(self, now):
        with self.d.lock:
            self.clock.return_value = now
            self.d._wake()

    def test_due_below_watermark_then_recovery_without_input(self):
        # Persist a watermark past the next deadline, as a grant could do.
        # 模拟授权把时间水位推进至下次到期之后。
        with self.d.lock:
            self.d.identity["clock"] = 1050
            self.d._save()
        self.wake(1030)
        self.assertEqual(self.waits.get(timeout=3), 1)
        self.assertEqual(self.count(), 1)
        self.wake(1050)
        self.assertEqual(self.waits.get(timeout=3), 10)
        self.assertEqual(self.count(), 2)
        self.d.close()
        self.assertFalse(self.d._timer.is_alive())
        self.assertEqual(self.saved["base"]["tasks"], [])
        self.assertEqual(self.saved["identity"]["grants"], [])

    def test_clock_fails_then_rolls_back_inside_tick(self):
        with self.d.lock:
            self.clock.side_effect = [ValueError(), 1010, 999, 1010, 1010, 1010]
            self.d._wake()
        for expected in (1, 1, 10):
            self.assertEqual(self.waits.get(timeout=3), expected)
            if expected == 1:
                with self.d.lock:
                    self.d._wake()
        self.assertEqual(self.count(), 2)

    def test_failed_save_stops_worker_and_restart_reads_durable_state(self):
        self.store.save.side_effect = OSError("volume unavailable")
        self.wake(1010)
        self.d._timer.join(timeout=3)
        self.assertFalse(self.d._timer.is_alive())
        self.assertEqual(self.d.user(dict(op="task.list")), dict(ok=False, error="unavailable"))
        self.assertEqual(self.count(), 1)
        self.d.close()
        self.store.save.side_effect = self.save
        self.clock.return_value = 1061
        self.d = self.boot()
        self.assertEqual(self.waits.get(timeout=3), 10)
        self.assertEqual(self.count(), 2)
        self.assertEqual(self.saved["memories"][0]["observations"][-1]["at"], 1061)

    def test_cancel_wins_when_final_observation_is_due(self):
        with self.d.lock:
            scope = dict(actor="alpha", name="note")
            for op in ("memory.pause", "memory.stop", "memory.forget", "identity.rotate"):
                with self.subTest(op=op):
                    self.ask("memory.set", **scope, goal="survey")
                    self.ask("memory.schedule", **scope, every=10, until=2000)
                    for _ in range(15):
                        self.d.memory.tick()
                        self.clock.return_value += 10
                    self.assertEqual(self.count(), 15)
                    self.store.save.reset_mock()
                    self.ask(op, **(scope if op != "identity.rotate" else dict(actor="alpha")))
                    self.store.save.assert_called_once()
                    if op in ("memory.pause", "memory.stop"):
                        self.assertEqual(self.count(), 15)
                    else:
                        self.assertNotIn("memories", self.saved)

    def test_timer_start_failure_joins_other_workers(self):
        failed = domain_service.Domain.__new__(domain_service.Domain)
        with patch.object(domain_service, "Thread") as thread:
            thread.return_value.start.side_effect = RuntimeError("no timer")
            with self.assertRaisesRegex(RuntimeError, "no timer"):
                failed.__init__(self.store, Mock(healthy=True))
        self.assertTrue(failed.stopped)
        self.assertFalse(failed.goals.worker.is_alive())
        self.assertFalse(any(worker.is_alive() for worker in failed.jobs._workers))
