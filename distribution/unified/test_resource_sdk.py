"""Review commands using just the copied client. / 仅使用复制出的客户端预览命令。"""
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from . import agent_cli


class ResourceClient(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cwd = Path(temp.name)
        self.script = shutil.copy(Path(__file__).resolve().parents[2] / "sdk/resources/paos_resource.py", self.cwd)

    def run_client(self, raw, actor="alpha", name="note"):
        return subprocess.run([sys.executable, "-I", "-S", "-B", self.script, actor, name],
                              input=raw, capture_output=True, cwd=self.cwd, timeout=10)

    def test_console_roundtrip(self):
        from .resource_registry import discover
        state = dict(files={"note": dict(version=7, text="abc"), "notes": dict(version=1, text="def")},
                     protected=[], tasks=[], versions=[], schema="agent.2")
        out = io.StringIO()
        agent_cli.console(lambda request: dict(ok=True, data=discover(state)),
                          io.StringIO("resource list\n"), out, domain=True)
        reply = self.run_client(out.getvalue().encode("ascii"), "beta")
        self.assertEqual(reply.returncode, 0, reply.stderr)
        grant, call = reply.stdout.decode().splitlines()
        self.assertEqual(grant, "Review only | resource grant beta file.inspect note 7 1 300")
        self.assertEqual(call, "After approval | resource call beta G")
        self.assertEqual(agent_cli.parse(grant.split(" | ")[1], domain=True),
                         dict(op="resource.grant", actor="beta", cap="file.inspect",
                              name="note", version=7, uses=1, seconds=300))
        with self.assertRaises(ValueError):
            agent_cli.parse(call.split(" | ")[1], domain=True)
        self.assertEqual(agent_cli.parse(call.split(" | ")[1].replace("G", "3"), domain=True),
                         dict(op="resource.call", actor="beta", grant=3))

    def test_rejects_ambiguous_or_untrusted_data(self):
        row = dict(cap="file.inspect", name="note", version=7)
        def wire(*rows):
            return json.dumps(dict(ok=True, data=rows)).encode()
        good = wire(row)
        for raw in (wire(), wire(dict(row, name="notes")), wire(dict(row, cap="file.protect")),
                    wire(dict(row, version=True)), wire(row, row), wire(row, dict(row, version=8)),
                    wire(row, dict(row, cap="file.protect", version=8)), wire(dict(row, text="secret")),
                    good.replace(b'"ok":', b'"ok":false,"ok":'), good + good, good + b" " * 8192,
                    b'{"ok":false,"error":"denied"}'):
            with self.subTest(raw=raw[:100]):
                failed = self.run_client(raw)
                self.assertNotEqual(failed.returncode, 0)
                self.assertEqual(failed.stdout, b"")
        for actor, name in (("root", "note"), ("alpha\nquit", "note"), ("alpha", "note\nquit")):
            self.assertNotEqual(self.run_client(good, actor, name).returncode, 0)
