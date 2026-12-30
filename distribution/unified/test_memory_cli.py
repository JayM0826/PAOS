"""Owner-only event preferences. / 仅限操作员的事件偏好。"""
import io
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import threading
import time
import unittest
from unittest.mock import Mock, patch

from . import agent_cli


class MemoryCommands(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "linux" and os.getenv("PAOS_CORE_CLI"), "Linux + Rust Core")
    def test_service_main_observes_while_readline_blocks_and_joins_on_eof(self):
        from ..assistant import core
        from . import agent_core, agent_service, agent_store

        root = Path(self.enterContext(TemporaryDirectory()))
        path = root / "domain.img"
        path.write_bytes(agent_store.blank())
        volume = agent_store.Store(path)
        runtime = agent_core.Runtime(root)
        save = volume.save
        written = threading.Event()
        workers = []

        def trace(state):
            save(state)
            if state.get("memories") and state["memories"][0]["count"] >= 2:
                workers.append(threading.current_thread())
                written.set()

        commands = iter(["file put note hello\n", "memory set alpha survey note\n",
                         f"memory schedule alpha note 1 {int(time.time()) + 60}\n"])

        def readline(limit):
            line = next(commands, None)
            if line is not None:
                return line
            # A show command can itself tick the schedule. Only wait for durable writes.
            # 查询也会触发观测，只等待后台落盘，随后用 EOF 退出。
            self.assertTrue(written.wait(10), output.getvalue())
            return ""

        output = io.StringIO()
        with (patch.object(core, "CLI", os.environ["PAOS_CORE_CLI"]),
              patch.object(agent_store, "Store", return_value=volume),
              patch.object(agent_core, "Runtime", return_value=runtime),
              patch.object(volume, "save", trace),
              patch.object(sys, "stdin", Mock(readline=readline)),
              patch.object(sys, "stdout", output)):
            agent_service.main()
        self.assertTrue(workers)
        self.assertTrue(all(not worker.is_alive() for worker in workers))
        with agent_store.Store(path) as reopened:
            state = reopened.load()
        first, second = state["memories"][0]["observations"][:2]
        self.assertLess(first["at"], second["at"])
        self.assertEqual(state["base"]["tasks"], [])
        self.assertEqual(state["identity"]["grants"], [])

    def test_only_domain_operator_can_use_memory(self):
        samples = {"memory list": {"op": "memory.list"}}
        for verb in ("show", "pause", "resume", "forget", "stop"):
            samples[f"memory {verb} beta file2"] = dict(op="memory." + verb, actor="beta", name="file2")
        for goal in ("audit", "guard", "survey"):
            samples[f"memory set alpha {goal} note"] = dict(op="memory.set", actor="alpha", goal=goal, name="note")
        for g in (1, 32):
            samples[f"memory arm alpha note {g}"] = dict(op="memory.arm", actor="alpha", name="note", grant=g)
        for every, until in ((1, 2**63-1), (86400, 90000)):
            samples[f"memory schedule alpha note {every} {until}"] = dict(
                op="memory.schedule", actor="alpha", name="note", every=every, until=until)
        for v, label in ((1, "stop"), (2**63-1, "recheck")):
            samples[f"memory suggest beta note {v} {label}"] = dict(
                op="memory.suggest", actor="beta", name="note", version=v, label=label)
        for line, request in samples.items():
            with self.subTest(line=line):
                self.assertEqual(agent_cli.parse("paos " + line + "\r\n", domain=True), request)
                with self.assertRaises(ValueError):
                    agent_cli.parse(line)
                with self.assertRaises(ValueError):
                    agent_cli.parse("as alpha " + line, domain=True)

    def test_reject_malformed_lines_before_dispatch(self):
        lines = ["list alpha", "set alpha survey", "set visitor guard note", "set alpha read note",
                 "set alpha audit ../note", "show alpha -", "forget beta note extra", "resume beta A",
                 "pause alpha 123", "arm alpha note", "arm alpha note 1 2", "suggest beta note 1 run",
                 "suggest beta note 1 stop grant", "suggest beta note 1", "suggest alpha - 1 stop"]
        for bad in ("0", "-1", "01", "+1", "1.0", "1;quit", str(2**63)):
            lines.extend([f"arm alpha note {bad}", f"suggest beta note {bad} stop"])
        lines.append("arm alpha note 33")
        lines.extend(["schedule alpha note 86401 90000", "schedule alpha note 0 90000",
                      "schedule alpha note 60", "schedule alpha note 60 90000 extra",
                      "schedule alpha note 3600 " + str(2**63), "stop alpha note 1"])
        writer, out = Mock(), io.StringIO()
        text = "".join(f"memory {line}\n" for line in lines) + "memory arm alpha note 1"
        agent_cli.console(writer, io.StringIO(text), out, domain=True)
        writer.assert_not_called()
        self.assertEqual(list(map(json.loads, out.getvalue().splitlines())),
                         [dict(ok=False, error="invalid")] * (len(lines)+1))

    def test_no_implicit_grant_or_replay(self):
        writer, out = Mock(side_effect=OSError), io.StringIO()
        agent_cli.console(writer, io.StringIO("help\nmemory suggest alpha note 2 recheck\n"), out, domain=True)
        help_reply, error = map(json.loads, out.getvalue().splitlines())
        self.assertIn("memory list", help_reply["data"]["commands"])
        self.assertEqual(error, dict(ok=False, error="uncertain"))
        writer.assert_called_once_with(dict(op="memory.suggest", actor="alpha", name="note",
                                           version=2, label="recheck"))
