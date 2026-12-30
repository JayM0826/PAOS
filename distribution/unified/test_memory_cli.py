"""Owner-only event preferences. / 仅限操作员的事件偏好。"""
import io
import json
import unittest
from unittest.mock import Mock

from . import agent_cli


class MemoryCommands(unittest.TestCase):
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
