"""Operator resource commands. / 操作员资源指令。"""
import io
import json
import unittest
from unittest.mock import Mock, call

from . import agent_cli


class ResourceCommands(unittest.TestCase):
    def test_scopes_and_domain_only(self):
        examples = {
            "resource list": dict(op="resource.list"),
            "resource grant alpha file.inspect note 1 2 900": dict(
                op="resource.grant", actor="alpha", cap="file.inspect", name="note", version=1, uses=2, seconds=900),
            "resource grant beta file.protect x9 9223372036854775807 32 86400": dict(
                op="resource.grant", actor="beta", cap="file.protect", name="x9", version=2**63-1, uses=32, seconds=86400),
            "resource grant beta memory.read - 0 1 1": dict(
                op="resource.grant", actor="beta", cap="memory.read", name="", version=0, uses=1, seconds=1),
            "resource call beta 32": dict(op="resource.call", actor="beta", grant=32),
        }
        for command, expected in examples.items():
            with self.subTest(command=command):
                self.assertEqual(agent_cli.parse("paos " + command + "\r\n", domain=True), expected)
                with self.assertRaises(ValueError):
                    agent_cli.parse(command)
                with self.assertRaises(ValueError):
                    agent_cli.parse("as alpha " + command, domain=True)

    def test_reject_without_dispatch(self):
        lines = ["resource list extra", "resource call alpha 0", "resource call beta 33",
                 "resource call root 1", "resource call alpha 01", "resource call alpha 1 note",
                 "resource grant root file.inspect note 1 1 1"]
        lines += ["resource grant alpha " + tail for tail in (
            "memory.read - 1 1 1", "memory.read note 0 1 1", "memory.read - 00 1 1",
            "file.inspect note 0 1 1", "file.inspect - 1 1 1", "file.read note 1 1 1",
            "file.inspect note 9223372036854775808 1 1", "file.inspect note 01 1 1",
            "file.protect ../note 1 1 1", "file.inspect note 1 33 1", "file.inspect note 1 1 86401",
            "file.inspect note 1 1", "file.inspect note 1 1 1 extra")]
        lines.append("resource call alpha 1")  # Missing final newline / 缺少行尾换行符
        output, dispatch = io.StringIO(), Mock()
        agent_cli.console(dispatch, io.StringIO("\n".join(lines)), output, domain=True)
        dispatch.assert_not_called()
        self.assertEqual(list(map(json.loads, output.getvalue().splitlines())),
                         [dict(ok=False, error="invalid")] * len(lines))

    def test_explicit_call_no_replay(self):
        output = io.StringIO()
        dispatch = Mock(side_effect=[dict(ok=True, data=[]), OSError()])
        agent_cli.console(dispatch, io.StringIO("help\nresource list\nresource call alpha 1\n"), output, domain=True)
        help_reply, discovery, last = map(json.loads, output.getvalue().splitlines())
        self.assertIn("resource call ACTOR G", help_reply["data"]["commands"])
        self.assertEqual(discovery, dict(ok=True, data=[]))
        self.assertEqual(last, dict(ok=False, error="uncertain"))
        self.assertEqual(dispatch.call_args_list, [
            call(dict(op="resource.list")), call(dict(op="resource.call", actor="alpha", grant=1))])
