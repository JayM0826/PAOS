"""Real Rust Core, Linux peer and private synthetic volume. / 真实 Rust Core、Linux 对端与私有合成卷。"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event
import time
import unittest
from unittest.mock import patch

from ..assistant import core
from . import agent_cli, agent_core, agent_store, domain_identity, domain_peer, domain_service


@unittest.skipUnless(sys.platform == "linux" and os.getenv("PAOS_CORE_CLI"), "Linux + Rust Core")
class DomainIntegration(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(core, "CLI", os.environ["PAOS_CORE_CLI"]))
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.path = self.root / "domain.img"
        self.path.write_bytes(agent_store.blank())
        self.clock = self.enterContext(patch.object(domain_identity, "_now", return_value=1000))

    @contextmanager
    def boot(self, hook=lambda stage: None):
        with agent_store.Store(self.path, hook) as store, agent_core.Runtime(self.root) as runtime:
            self.domain = domain_service.Domain(store, runtime)
            try:
                yield runtime
            finally:
                self.domain.close()

    def ask(self, line, *, denied=False):
        reply = self.domain.user(agent_cli.parse(line, domain=True))
        self.assertIs(reply["ok"], not denied, (line, reply))
        return reply["error" if denied else "data"]

    def test_manual_grant_bound_to_actor_and_single_use(self):
        with self.boot():
            self.ask("file put note hello")
            self.ask("as alpha task create file.inspect note")
            self.ask("as alpha task run 1", denied=True)
            self.assertFalse(self.domain.as_agent("alpha", dict(op="task.approve", id=1))["ok"])
            self.ask("task approve 1")
            self.ask("as beta task run 1", denied=True)
        with self.boot():
            done = self.domain.as_agent("alpha", dict(op="task.run", id=1))
            self.assertEqual(done, dict(ok=True, data=dict(id=1, status="done", name="note",
                                                          cap="file.inspect", result=5)))
            self.ask("as beta task receipt 1", denied=True)
        with self.boot():
            self.assertEqual(self.ask("as alpha task receipt 1"), done["data"])
            self.ask("as alpha task run 1", denied=True)

    def test_scoped_grant_exhaustion_and_file_version(self):
        with self.boot():
            self.ask("file put note hello")
            self.ask("grant issue beta file.inspect note 1 60")
            self.ask("as beta task create file.inspect note")
            self.ask("as alpha task run 1 grant 1", denied=True)
            self.ask("as beta task run 1", denied=True)
            self.assertEqual(self.ask("as beta task run 1 grant 1")["result"], 5)
            self.ask("grant issue beta file.inspect note 1 60")
        with self.boot():
            self.ask("as beta task create file.inspect note")
            self.ask("as beta task run 2 grant 1", denied=True)
            self.ask("file put note new")
            self.ask("as beta task create file.inspect note")
            self.ask("as beta task run 3 grant 2", denied=True)
            self.assertEqual(self.ask("task show 3")["status"], "draft")

    def test_expiry_watermark_survives_rollback(self):
        with self.boot():
            self.ask("grant issue alpha memory.read 1 30")
            self.ask("as alpha task create memory.read")
            self.clock.return_value = 1030
            self.ask("as alpha task run 1 grant 1", denied=True)
        self.clock.return_value = 1010
        with self.boot():
            self.ask("as alpha task run 1 grant 1", denied=True)
            self.ask("grant revoke 1")
        self.clock.return_value = 1040
        with self.boot():
            self.assertTrue(self.ask("grant list")[0]["revoked"])
            self.assertEqual(self.ask("task show 1")["status"], "draft")

    def test_lost_dispatch_ack_consumes_grant_before_effect(self):
        with self.boot():
            self.ask("file put note hello")
            self.ask("grant issue alpha file.protect note 1 60")
            self.ask("as alpha task create file.protect note")

        def lose_ack(stage):
            if stage == "committed":
                raise OSError("lost publication acknowledgement")

        with self.boot(lose_ack) as runtime, patch.object(runtime, "execute", wraps=runtime.execute) as execute:
            self.assertEqual(self.ask("as alpha task run 1 grant 1", denied=True), "uncertain")
            execute.assert_not_called()
        with self.boot():
            self.assertEqual(self.ask("file protected"), [])
            self.assertEqual(self.ask("task show 1")["status"], "uncertain")
            self.assertEqual(self.ask("grant list")[0]["remaining"], 0)
            self.ask("as alpha task run 1 grant 1", denied=True)
            self.ask("task approve 1", denied=True)

    def test_rotation_revokes_and_jobs_are_volatile(self):
        with self.boot():
            self.ask("grant issue beta memory.read 2 60")
            self.ask("as beta task create memory.read")
            self.ask("job submit beta 1 grant 1")
            end = time.monotonic() + 10
            while (jobs := self.ask("job list"))[0]["status"] in ("queued", "running"):
                self.assertLess(time.monotonic(), end)
                time.sleep(.01)
            self.assertEqual(jobs, [dict(id=1, task=1, actor="beta", status="done")])
            self.ask("identity rotate beta")
        with self.boot():
            self.assertEqual(self.ask("job list"), [])
            self.assertEqual(self.ask("task receipt 1")["status"], "done")
            self.ask("as beta task create memory.read")
            self.ask("as beta task run 2 grant 1", denied=True)

    def test_lost_receipt_after_commit_never_replays(self):
        with self.boot():
            self.ask("file put note hello")
            self.ask("as alpha task create file.protect note")
            self.ask("task approve 1")

        # Lose only the final acknowledgement, after the real effect is committed.
        # 只在真实效果持久化后丢失最后一条回执。
        def lose_final_ack(stage):
            if stage == "committed" and effect_ran:
                raise OSError("lost final acknowledgement")

        effect_ran = False
        with self.boot(lose_final_ack) as runtime:
            execute = runtime.execute

            def remember(*args):
                nonlocal effect_ran
                value = execute(*args)
                effect_ran = True
                return value

            with patch.object(runtime, "execute", side_effect=remember):
                self.assertEqual(self.ask("as alpha task run 1", denied=True), "uncertain")
        self.assertTrue(effect_ran)
        with self.boot():
            self.assertEqual(self.ask("file protected"), ["note"])
            self.assertEqual(self.ask("task receipt 1")["result"], 1)
            self.ask("as alpha task run 1", denied=True)
            self.ask("file put note changed", denied=True)
            self.ask("file unprotect note")
            self.assertEqual(self.ask("file put note changed")["version"], 2)

    @contextmanager
    def pause_requests(self, *keys):
        # Hold selected requests after Linux credential checks and before dispatch.
        # 完成 Linux 对端核验后、实际派发前暂停指定请求。
        reached = {key: Event() for key in keys}
        release = Event()
        invoke = domain_peer.invoke

        def delayed(actor, req, dispatch):
            def intercept(bound, request):
                event = reached.get((bound, request["op"], request.get("id")))
                if event is not None and not event.is_set():
                    event.set()
                    if not release.wait(20):
                        raise TimeoutError
                return dispatch(bound, request)
            return invoke(actor, req, intercept)

        def ready():
            for event in reached.values():
                self.assertTrue(event.wait(10), "request did not reach peer")

        with patch.object(domain_peer, "invoke", new=delayed):
            try:
                yield ready
            finally:
                release.set()

    def test_delayed_old_actor_cannot_borrow_new_epoch(self):
        with self.boot(), ThreadPoolExecutor(max_workers=2) as pool:
            with self.pause_requests(("alpha", "task.create", None), ("alpha", "task.run", 1)) as ready:
                create = pool.submit(self.domain.as_agent, "alpha", dict(op="task.create", cap="memory.read"))
                run = pool.submit(self.domain.as_agent, "alpha", dict(op="task.run", id=1, grant=1))
                ready()
                self.ask("identity rotate alpha")
                self.ask("grant issue alpha memory.read 1 60")
                self.assertEqual(self.ask("as alpha task create memory.read")["id"], 1)
            for future in (create, run):
                self.assertEqual(future.result(timeout=10), dict(ok=False, error="denied"))
            self.assertEqual(self.ask("grant list")[0]["remaining"], 1)
            self.assertEqual([t["status"] for t in self.ask("task list")], ["draft"])
            self.assertEqual(self.ask("task access 1")["epoch"], 2)
            self.assertEqual(self.ask("as alpha task run 1 grant 1")["status"], "done")

    def settled_jobs(self):
        end = time.monotonic() + 10
        while True:
            statuses = [r["status"] for r in self.ask("job list")]
            if not {"queued", "running"}.intersection(statuses):
                return statuses
            self.assertLess(time.monotonic(), end)
            time.sleep(.01)

    def test_two_workers_compete_for_last_use(self):
        with self.boot():
            self.ask("grant issue alpha memory.read 1 60")
            self.ask("as alpha task create memory.read")
            self.ask("as alpha task create memory.read")
            with self.pause_requests(("alpha", "task.run", 1), ("alpha", "task.run", 2)) as ready:
                self.ask("job submit alpha 1 grant 1")
                self.ask("job submit alpha 2 grant 1")
                ready()
            self.assertCountEqual(self.settled_jobs(), ["done", "denied"])
            self.assertEqual(self.ask("grant list")[0]["remaining"], 0)
            self.assertCountEqual([t["status"] for t in self.ask("task list")], ["done", "draft"])

    def test_queued_jobs_recheck_revocation_and_file_version(self):
        with self.boot():
            self.ask("file put note hello")
            self.ask("grant issue beta memory.read 1 60")
            self.ask("grant issue beta file.protect note 1 60")
            for _ in range(2):
                self.ask("as alpha task create memory.read")
            self.ask("as beta task create memory.read")
            self.ask("as beta task create file.protect note")
            with self.pause_requests(("alpha", "task.run", 1), ("alpha", "task.run", 2)) as ready:
                self.ask("job submit alpha 1")
                self.ask("job submit alpha 2")
                ready()
                self.ask("job submit beta 3 grant 1")
                self.ask("job submit beta 4 grant 2")
                self.assertEqual([j["status"] for j in self.ask("job list")], ["running"]*2 + ["queued"]*2)
                self.ask("grant revoke 1")
                self.ask("file put note revised")
            self.assertEqual(self.settled_jobs(), ["denied"]*4)
            self.assertEqual([g["remaining"] for g in self.ask("grant list")], [1, 1])
            self.assertEqual(self.ask("task show 3")["status"], "draft")
            self.assertEqual(self.ask("task show 4")["status"], "revoked")
            self.assertEqual(self.ask("file protected"), [])
