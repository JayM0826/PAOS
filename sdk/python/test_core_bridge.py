"""Optional host integration with a copied SDK. / 可选的 SDK 副本与宿主集成验证。"""
from contextlib import closing
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
from shutil import copyfile
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


@unittest.skipUnless(sys.platform == "linux" and os.getenv("PAOS_CORE_CLI"),
                     "optional Linux integration requires PAOS_CORE_CLI")
class CoreBridge(unittest.TestCase):
    def setUp(self):
        cli = Path(os.environ["PAOS_CORE_CLI"])
        self.assertTrue(cli.is_absolute() and cli.is_file() and os.access(cli, os.X_OK))
        source = Path(__file__).resolve().parent
        external = Path(self.enterContext(TemporaryDirectory()))
        copied = copyfile(source / "paos_sdk.py", external / "paos_sdk.py")
        spec = spec_from_file_location("external_paos_sdk", copied)
        sdk = module_from_spec(spec)
        spec.loader.exec_module(sdk)
        self.assertEqual(Path(sdk.__file__), copied)

        # Only the trusted test host loads the checkout. No SDK import from the tree.
        # 仅可信测试宿主载入仓库，客户端使用独立目录中的单文件副本。
        self.checkout = source.parent.parent
        self.assertTrue((self.checkout / "distribution/unified/agent_service.py").is_file())
        self.enterContext(patch.object(sys, "path", [str(self.checkout), *sys.path]))
        from distribution.assistant import core
        from distribution.unified import agent_store

        self.assertTrue(Path(agent_store.__file__).resolve().is_relative_to(self.checkout))
        self.enterContext(patch.object(core, "CLI", str(cli)))
        self.sdk = sdk
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.volume = self.root / "agent.img"
        self.volume.write_bytes(agent_store.blank())

    def test_copied_client_with_private_core_and_reopened_volume(self):
        from distribution.unified import agent_core, agent_service, agent_store

        self.assertTrue(Path(agent_service.__file__).resolve().is_relative_to(self.checkout))
        sdk, root, volume = self.sdk, self.root, self.volume
        denied = {"ok": False, "error": "denied"}

        def data(reply):
            self.assertIs(reply["ok"], True, reply)
            return reply["data"]

        with agent_store.Store(volume) as store, agent_core.Runtime(root) as runtime:
            host = agent_service.Service(store, runtime)
            client = sdk.Client(host.agent)
            self.assertEqual(data(client.system_status()), dict(core="ready", tasks=0))
            services = data(client.service_list())
            self.assertEqual({s["cap"] for s in services}, {"file.inspect", "file.protect", "memory.read"})
            for service in services:
                self.assertEqual(service["approval"], "once")
                self.assertIs(service["outbound"], False)
            text = "local sample"
            data(host.user(dict(op="file.put", name="demo", text=text)))
            self.assertEqual(client.file_list(), denied)
            draft = data(client.task_create("file.inspect", "demo"))
            n = draft["id"]
            self.assertEqual(draft["status"], "draft")
            self.assertFalse(hasattr(client, "task_approve"))
            # Bypass the SDK to check the actual endpoint. / 绕过 SDK 核验真实权限边界。
            self.assertEqual(host.agent(dict(op="task.approve", id=n)), denied)
            self.assertEqual(host.agent(dict(op="task.run", id=n, owner=True)), denied)
            self.assertEqual(client.task_run(n), denied)
            self.assertEqual(data(client.task_show(n)), draft)
            data(host.user(dict(op="task.approve", id=n)))
            receipt = data(client.task_run(n))
            self.assertEqual(receipt, dict(draft, status="done", result=len(text)))
            self.assertEqual(data(client.task_receipt(n)), receipt)
            self.assertEqual(client.task_run(n), denied)

            second = data(client.task_create("memory.read"))
            m = second["id"]
            data(host.user(dict(op="task.approve", id=m)))
            revoked = data(host.user(dict(op="task.revoke", id=m)))
            self.assertEqual(revoked, dict(second, status="revoked"))
            self.assertEqual(client.task_run(m), denied)
            self.assertEqual(client.task_receipt(m), denied)

            protection = data(client.task_create("file.protect", "demo"))
            p = protection["id"]
            self.assertEqual(client.task_run(p), denied)
            data(host.user(dict(op="task.approve", id=p)))
            protected = data(client.task_run(p))
            self.assertEqual(protected, dict(protection, status="done", result=1))
            self.assertIs(type(protected["result"]), int)
            query = dict(op="file.protected")
            unlock = dict(op="file.unprotect", name="demo")
            update = dict(op="file.put", name="demo", text="replacement")
            self.assertEqual(host.agent(query), denied)
            self.assertEqual(host.agent(unlock), denied)
            self.assertEqual(data(host.user(query)), ["demo"])
            self.assertFalse(host.user(update)["ok"])

        self.assertEqual(list(root.iterdir()), [volume])
        with agent_store.Store(volume) as store, agent_core.Runtime(root) as runtime:
            host = agent_service.Service(store, runtime)
            client = sdk.Client(host.agent)
            self.assertEqual(data(client.task_list()), [receipt, revoked, protected])
            self.assertEqual(data(client.task_receipt(n)), receipt)
            self.assertEqual(data(client.task_show(m)), revoked)
            self.assertEqual(client.task_receipt(m), denied)
            self.assertEqual(data(client.task_receipt(p)), protected)
            self.assertEqual(data(host.user(query)), ["demo"])
            self.assertEqual(host.agent(unlock), denied)
            self.assertFalse(host.user(update)["ok"])
            self.assertIs(data(host.user(unlock)), True)
            self.assertEqual(data(host.user(query)), [])
            data(host.user(update))
            self.assertEqual(data(client.task_receipt(p)), protected)
            for task_id in (n, m, p):
                self.assertEqual(client.task_run(task_id), denied)

    def test_scoped_grants_across_agents_and_reopen(self):
        from distribution.unified import agent_core, agent_store, domain_service

        self.assertTrue(Path(domain_service.__file__).resolve().is_relative_to(self.checkout))

        def data(reply):
            self.assertIs(reply["ok"], True, reply)
            return reply["data"]

        def denied(reply):
            self.assertEqual(reply, {"ok": False, "error": "denied"})

        def clients(domain):
            # Only this trusted host binds identities. / 身份只由可信宿主绑定。
            return (self.sdk.Client(lambda req: domain.as_agent("alpha", req)),
                    self.sdk.Client(lambda req: domain.as_agent("beta", req)))

        issue = dict(op="grant.issue", actor="alpha", cap="file.inspect",
                     name="note", uses=2, seconds=3600)
        with (agent_store.Store(self.volume) as store, agent_core.Runtime(self.root) as runtime,
              closing(domain_service.Domain(store, runtime)) as domain):
            alpha, beta = clients(domain)
            data(domain.user(dict(op="file.put", name="note", text="hi")))
            data(domain.user(dict(op="file.put", name="other", text="abc")))
            denied(domain.as_agent("alpha", issue))
            gid = data(domain.user(issue))["id"]
            n = data(alpha.task_create("file.inspect", "note"))["id"]
            wrong = data(alpha.task_create("file.inspect", "other"))["id"]
            foreign = data(beta.task_create("file.inspect", "note"))["id"]
            denied(beta.task_show(n))
            denied(beta.task_run(n, grant=gid))
            denied(beta.task_run(foreign, grant=gid))
            denied(domain.as_agent("beta", dict(op="task.run", id=n, actor="alpha", grant=gid)))
            denied(alpha.task_run(wrong, grant=gid))
            denied(alpha.task_run(n))
            self.assertEqual(data(alpha.task_show(n))["id"], n)
            first = data(alpha.task_run(n, grant=gid))
            self.assertEqual(first["id"], n)
            self.assertEqual(first["status"], "done")
            self.assertEqual(first["result"], 2)
            self.assertEqual(data(alpha.task_receipt(n)), first)
            denied(beta.task_receipt(n))
            denied(alpha.task_run(n, grant=gid))
            revoked = data(domain.user(issue))["id"]
            self.assertNotEqual(gid, revoked)
            data(domain.user(dict(op="grant.revoke", id=revoked)))
            second = data(alpha.task_create("file.inspect", "note"))["id"]
            denied(alpha.task_run(second, grant=revoked))

        # Fresh Core, same volume. / 使用同一卷，重新创建核心。
        with (agent_store.Store(self.volume) as store, agent_core.Runtime(self.root) as runtime,
              closing(domain_service.Domain(store, runtime)) as domain):
            alpha, beta = clients(domain)
            self.assertEqual(data(alpha.task_receipt(n)), first)
            denied(beta.task_receipt(n))
            denied(alpha.task_run(second, grant=revoked))
            denied(alpha.task_run(n, grant=gid))
            last = data(alpha.task_run(second, grant=gid))
            self.assertEqual(last["id"], second)
            self.assertEqual(last["result"], 2)
            self.assertEqual(data(alpha.task_receipt(second)), last)
            denied(beta.task_receipt(second))
            third = data(alpha.task_create("file.inspect", "note"))["id"]
            denied(alpha.task_run(third, grant=gid))
            denied(alpha.task_receipt(third))


if __name__ == "__main__":
    unittest.main()
