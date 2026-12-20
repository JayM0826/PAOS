"""Run real CLI and worker processes against a private store.
通过真实命令行和工作进程验证私有数据库中的状态。
"""
import os
from pathlib import Path
import select
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from . import supervisor, trust, worker
from .client import Client


class BoundaryTests(unittest.TestCase):
    def test_invalid_identifiers_rejected_before_cli(self):
        client = Mock()
        for task in (True, 0, None, "", "x" * 97, "t\n", "ø"):
            with self.subTest(task=task), self.assertRaises(RuntimeError):
                supervisor.run(client, Path("unused"), task, [3])
        client.call.assert_not_called()

    def test_false_is_not_a_claim_index(self):
        client = Mock()
        client.call.side_effect = [
            dict(state="READY", next=0, result=None,
                 steps=[dict(index=0, service="stats", result=None)]),
            dict(services=[dict(id="stats", device="d", state="RUNNING",
                                capability="stats.median")]),
            dict(service="stats", index=False), {},
        ]
        with patch.object(worker, "run") as dispatch, self.assertRaisesRegex(RuntimeError, "claim"):
            supervisor.run(client, Path("unused"), "t", [3])
        dispatch.assert_not_called()
        client.call.assert_called_with("interrupt", id="t", index=0)


@unittest.skipUnless(os.environ.get("PAOS_CORE_CLI"), "requires PAOS_CORE_CLI")
class SupervisorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cli = Path(os.environ["PAOS_CORE_CLI"])
        root = Path(cls.enterClassContext(TemporaryDirectory())).resolve()
        cls.binary = root / "worker"
        cls.crash = root / "crash" / "worker"
        cls.crash.parent.mkdir(mode=0o700)
        cc = ["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
        subprocess.run([*cc, Path(__file__).with_name("worker.c"), "-o", cls.binary],
                       check=True, timeout=30)
        subprocess.run([*cc, "-x", "c", "-", "-o", cls.crash],
                       input=b"#include <signal.h>\nint main(void){return raise(SIGKILL);}\n",
                       check=True, timeout=30)

    def setUp(self):
        self.db = Path(self.enterContext(TemporaryDirectory())).resolve() / "core.db"
        self.core = self.enterContext(Client(self.cli, self.db, "lab", "system-init"))
        self.call = self.core.call
        self.call("enroll", id="u", kind="user")
        self.call("enroll", id="d", kind="device")

    def register(self, service="stats", capability="stats.median"):
        self.call("register", id=service, device="d", capability=capability)
        self.call("start_service", id=service)

    def submit(self, task="t", services=("stats",)):
        steps = []
        for i, service in enumerate(services):
            grant = f"g.{task}.{i}"
            self.call("grant", id=grant, actor="u", service=service, task=task)
            steps.append(dict(service=service, grant=grant))
        self.call("submit", id=task, actor="u", priority=1, steps=steps)

    def observe(self, state, result=None):
        with Client(self.cli, self.db, "lab", "system-read") as reader:
            self.assertEqual(reader.call("inspect", id="t"),
                             dict(state=state, next=int(state == "DONE"), result=result))

    def test_median_receipt_survives_reopen_without_replay(self):
        self.register("statr".ljust(96, "z"))
        self.register()
        self.register("stats.extra")
        self.submit()
        self.assertEqual(supervisor.run(self.core, self.binary, "t", [19, 7, 3, 11, 23]), 11)
        self.observe("DONE", "11")
        with self.assertRaises(RuntimeError):
            supervisor.run(self.core, self.binary, "t", [1])
        self.observe("DONE", "11")

    def test_wrong_capability_left_for_its_owner(self):
        self.register(capability="stats.sum")
        self.submit()
        with self.assertRaises(RuntimeError):
            supervisor.run(self.core, self.binary, "t", [3])
        self.observe("READY")

    def test_wrong_service_or_plan_or_input_never_claimed(self):
        self.register()
        self.register("other")
        for services, samples in [(("other",), [3]), (("stats", "stats"), [3]),
                                  (("stats",), [True])]:
            with self.subTest(services=services, samples=samples):
                task = f"plan.{services[0]}.{len(services)}"
                self.submit(task, services)
                with self.assertRaises(RuntimeError):
                    supervisor.run(self.core, self.binary, task, samples)
                self.call("cancel", id=task)

    def test_crashed_child_interrupted_once(self):
        self.register()
        self.submit()
        with patch.object(worker, "run", wraps=worker.run) as dispatch:
            with self.assertRaises(RuntimeError):
                supervisor.run(self.core, self.crash, "t", [3])
            self.observe("UNKNOWN")
            with self.assertRaises(RuntimeError):
                supervisor.run(self.core, self.binary, "t", [3])
            dispatch.assert_called_once_with(self.crash, [3])

    def test_lost_claim_race_never_interrupts_winner(self):
        self.register()
        self.submit()
        with Client(self.cli, self.db, "lab") as winner:
            def race(op, **fields):
                if op == "claim":
                    winner.call("claim", id="t")
                return self.call(op, **fields)

            with patch.object(self.core, "call", side_effect=race), self.assertRaises(RuntimeError):
                supervisor.run(self.core, self.binary, "t", [3])
            self.observe("RUNNING")
            winner.call("interrupt", id="t", index=0)

    def test_lost_claim_reply_requires_inspection(self):
        self.register()
        self.submit()

        def lose_reply(op, **fields):
            value = self.call(op, **fields)
            if op == "claim":
                raise RuntimeError("lost acknowledgement")
            return value

        with patch.object(self.core, "call", side_effect=lose_reply) as calls, \
                patch.object(worker, "run") as dispatch, self.assertRaisesRegex(RuntimeError, "lost"):
            supervisor.run(self.core, self.binary, "t", [3])
        calls.assert_called_with("claim", id="t")
        dispatch.assert_not_called()
        self.observe("RUNNING")

    def _cancel_on_reply(self, operation, cancellation):
        self.register()
        self.submit()
        wait = select.select

        def cancel(*args):
            # Core already replied but the cancelled client cannot reuse the stream.
            # Core 已回送结果，中断后的客户端不得再使用该命令流。
            self.assertTrue(wait(*args)[0])
            raise cancellation

        with self.assertRaises(type(cancellation)) as caught, \
                Client(self.cli, self.db, "lab") as client, \
                patch.object(worker, "run", wraps=worker.run) as dispatch:
            call = client.call

            def inject(op, **fields):
                if op == operation:
                    with patch.object(select, "select", cancel):
                        return call(op, **fields)
                return call(op, **fields)

            with patch.object(client, "call", side_effect=inject) as calls:
                supervisor.run(client, self.binary, "t", [3])
        self.assertIs(caught.exception, cancellation)
        calls.assert_called_with("interrupt", id="t", index=0)
        self.assertEqual(dispatch.call_count, int(operation == "finish"))

    def test_keyboard_interrupt_during_dispatch_check(self):
        self._cancel_on_reply("check", KeyboardInterrupt())
        self.observe("RUNNING")

    def test_system_exit_after_receipt_committed(self):
        self._cancel_on_reply("finish", SystemExit(17))
        self.observe("DONE", "3")

    def test_revoke_after_claim_prevents_dispatch(self):
        self.register()
        self.submit()

        def revoke(op, **fields):
            value = self.call(op, **fields)
            if op == "claim":
                self.call("revoke", id="g.t.0")
            return value

        with patch.object(self.core, "call", side_effect=revoke) as calls, \
                patch.object(worker, "run") as dispatch, self.assertRaises(RuntimeError):
            supervisor.run(self.core, self.binary, "t", [3])
        dispatch.assert_not_called()
        calls.assert_called_with("interrupt", id="t", index=0)
        self.observe("UNKNOWN")

    def test_restart_after_computation_discards_result_and_preserves_new_activation(self):
        self.register()
        self.submit()
        run_worker = worker.run

        def restart(binary, samples):
            value = run_worker(binary, samples)
            with Client(self.cli, self.db, "lab") as operator:
                operator.call("stop_service", id="stats")
                operator.call("start_service", id="stats")
            return value

        with patch.object(worker, "run", side_effect=restart), \
                patch.object(self.core, "call", wraps=self.call) as calls, \
                self.assertRaises(RuntimeError):
            supervisor.run(self.core, self.binary, "t", [3])
        self.assertEqual([c.args[0] for c in calls.call_args_list][-2:], ["check", "interrupt"])
        self.observe("UNKNOWN")
        self.submit("new")
        self.assertEqual(supervisor.run(self.core, self.binary, "new", [5]), 5)

    def test_revoke_after_last_check_blocked_by_atomic_finish(self):
        self.register()
        self.submit()

        def revoke(op, **fields):
            if op == "finish":
                self.call("revoke", id="g.t.0")
            return self.call(op, **fields)

        with patch.object(self.core, "call", side_effect=revoke), self.assertRaises(RuntimeError):
            supervisor.run(self.core, self.binary, "t", [3])
        self.observe("UNKNOWN")

    def test_authenticated_rotation_invalidates_inflight_grant(self):
        lab = self.db.parent / "lab"
        trust.provision(lab)
        user = trust.prove(lab, "user")
        device = trust.prove(lab, "device")
        self.call("bind_identity", id="u", fingerprint=user)
        self.call("bind_identity", id="d", fingerprint=device)
        self.register()
        self.call("trusted_grant", id="g", actor="u", service="stats", task="t",
                  user_epoch=1, user_fingerprint=user, device_epoch=1, device_fingerprint=device)
        self.call("submit", id="t", actor="u", priority=1, steps=[dict(service="stats", grant="g")])
        run_worker = worker.run

        def rotate(binary, samples):
            median = run_worker(binary, samples)
            self.call("rotate_identity", id="u", epoch=1, fingerprint=trust.prove(lab, "user2"))
            return median

        with patch.object(worker, "run", side_effect=rotate), self.assertRaises(RuntimeError):
            supervisor.run(self.core, self.binary, "t", [3])
        self.observe("UNKNOWN")
        self.assertEqual(self.call("identity", id="u")["epoch"], 2)

    def test_lost_finish_reply_never_redispatches_or_overwrites_receipt(self):
        self.register()
        self.submit()

        def lose_reply(op, **fields):
            value = self.call(op, **fields)
            if op == "finish":
                raise RuntimeError("lost acknowledgement")
            return value

        with patch.object(self.core, "call", side_effect=lose_reply), \
                patch.object(worker, "run", wraps=worker.run) as dispatch, \
                self.assertRaisesRegex(RuntimeError, "unconfirmed"):
            supervisor.run(self.core, self.binary, "t", [3])
        dispatch.assert_called_once_with(self.binary, [3])
        self.observe("DONE", "3")
