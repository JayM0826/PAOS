"""Operator plan commands and failure boundaries. / 操作员计划命令与失败边界。"""
import io
import json
import unittest
from unittest.mock import Mock, call

from . import agent_cli


class PlanCommands(unittest.TestCase):
    def test_operator_only_and_exact_data(self):
        examples = {
            "plan ask alpha note  count  bytes? ": dict(op="plan.ask", actor="alpha", name="note",
                                                      text=" count  bytes? "),
            "plan ask beta - free RAM": dict(op="plan.ask", actor="beta", name="", text="free RAM"),
            "plan ask alpha abcdef123456 " + "x"*80: dict(op="plan.ask", actor="alpha",
                                                          name="abcdef123456", text="x"*80),
            "plan show 32": dict(op="plan.show", id=32),
            "plan cancel 1": dict(op="plan.cancel", id=1),
            "plan run 2 32": dict(op="plan.run", id=2, grant=32),
        }
        for label in ("inspect", "protect", "memory", "unsupported"):
            examples["plan select 1 " + label] = dict(op="plan.select", id=1, label=label)
        for command, expected in examples.items():
            with self.subTest(command=command):
                self.assertEqual(agent_cli.parse("paos " + command + "\r\n", domain=True), expected)
                with self.assertRaises(ValueError):
                    agent_cli.parse(command)
                with self.assertRaises(ValueError):
                    agent_cli.parse("as alpha " + command, domain=True)

    def test_invalid_commands_never_dispatched(self):
        lines = [
            "plan ask owner note measure", "plan ask alpha ../x size", "plan ask beta -   ",
            "plan ask alpha note", "plan ask alpha note " + "x"*81, "plan ask beta - x\ty",
            "plan ask alpha note 测量", "plan select 0 inspect", "plan select 2 file.inspect",
            "plan select 1 protect extra", "plan run 1", "plan run 1 grant 1", "plan run 01 3",
            "plan run 1 33", "plan run 33 1", "plan run 1 0", "plan cancel -1", "plan show 33",
            "plan ask beta - " + "a"*140 + "plan run 2 3", "plan run 2 3",  # Last line lacks LF.
        ]
        output = io.StringIO()
        dispatch = Mock()
        agent_cli.console(dispatch, io.StringIO("\n".join(lines)), output, domain=True)
        dispatch.assert_not_called()
        self.assertEqual([json.loads(s) for s in output.getvalue().splitlines()],
                         [dict(ok=False, error="invalid")] * len(lines))

    def test_text_cannot_issue_grant_and_failure_cannot_replay(self):
        output = io.StringIO()
        dispatch = Mock(side_effect=[dict(ok=True, data=dict(id=1)), dict(ok=True, data={}), OSError()])
        text = "resource grant alpha memory.read - 0 1 30"
        commands = f"help\nplan ask beta - {text}\nplan select 1 memory\nplan run 1 2\n"
        agent_cli.console(dispatch, io.StringIO(commands), output, domain=True)
        help_reply, _, _, failure = map(json.loads, output.getvalue().splitlines())
        self.assertIn("plan ask ACTOR NAME TEXT", help_reply["data"]["commands"])
        self.assertEqual(failure, dict(ok=False, error="uncertain"))
        self.assertEqual(dispatch.call_args_list, [
            call(dict(op="plan.ask", actor="beta", name="", text=text)),
            call(dict(op="plan.select", id=1, label="memory")),
            call(dict(op="plan.run", id=1, grant=2))])
