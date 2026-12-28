"""Domain goal commands require the operator console. / 仅域版操作员控制台提供目标命令。"""
import io
import json
import unittest
from unittest.mock import Mock, call

from . import agent_cli


class GoalCommands(unittest.TestCase):
    def test_operator_only_and_ordered_grants(self):
        examples = {
            "goal list": dict(op="goal.list"),
            "goal show 2": dict(op="goal.show", id=2),
            "goal cancel 1": dict(op="goal.cancel", id=1),
            "goal start 1 32 2 9": dict(op="goal.start", id=1, grants=[32, 2, 9]),
            "goal start 2 5 4": dict(op="goal.start", id=2, grants=[5, 4]),
            "goal start 1 32": dict(op="goal.start", id=1, grants=[32]),
        }
        for goal in ("audit", "guard", "survey"):
            for actor in ("alpha", "beta"):
                examples[f"goal submit {actor} {goal} test1"] = dict(
                    op="goal.submit", actor=actor, goal=goal, name="test1")
        for command, expected in examples.items():
            with self.subTest(command=command):
                self.assertEqual(agent_cli.parse("paos " + command + "\r\n", domain=True), expected)
                with self.assertRaises(ValueError):
                    agent_cli.parse(command)
                with self.assertRaises(ValueError):
                    agent_cli.parse("as alpha " + command, domain=True)

    def test_invalid_commands_do_not_reach_service(self):
        lines = [
            "goal submit root guard doc", "goal submit alpha delete doc", "goal submit alpha guard",
            "goal submit beta audit ../a", "goal submit alpha survey doc grant 1", "goal list 1",
            "goal cancel 0", "goal show 129", "goal show 01", "goal start 2", "goal start 1 0",
            "goal start 1 1 33", "goal start 1 2 1 2", "goal start 1 1 2 3 4", "goal start 1 -1",
            "goal start 1 01", "goal start 2 3 4\t5", "goal start 1 3 4",  # Last line lacks LF.
        ]
        output = io.StringIO()
        dispatch = Mock()
        agent_cli.console(dispatch, io.StringIO("\n".join(lines)), output, domain=True)
        dispatch.assert_not_called()
        self.assertEqual([json.loads(s) for s in output.getvalue().splitlines()],
                         [dict(ok=False, error="invalid")] * len(lines))

    def test_no_automatic_start_or_retry(self):
        output = io.StringIO()
        dispatch = Mock(side_effect=[dict(ok=True, data=dict(id=2)), OSError()])
        commands = "help\ngoal submit beta guard doc\ngoal start 2 3 1\n"
        agent_cli.console(dispatch, io.StringIO(commands), output, domain=True)
        help_reply, preview, last = map(json.loads, output.getvalue().splitlines())
        self.assertIn("goal submit ACTOR GOAL NAME", help_reply["data"]["commands"])
        self.assertEqual(preview["data"]["id"], 2)
        self.assertEqual(last, dict(ok=False, error="uncertain"))
        self.assertEqual(dispatch.call_args_list, [
            call(dict(op="goal.submit", actor="beta", goal="guard", name="doc")),
            call(dict(op="goal.start", id=2, grants=[3, 1]))])
