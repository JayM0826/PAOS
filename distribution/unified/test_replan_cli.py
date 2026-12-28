"""Owner-only goal recovery commands. / 仅限操作员恢复目标。"""
import io
import json
import unittest
from unittest.mock import Mock, call

from . import agent_cli


class RecoveryCommands(unittest.TestCase):
    def test_domain_operator_only(self):
        examples = {
            "goal step 32 1": dict(op="goal.step", id=32, grant=1),
            "goal step 1 32": dict(op="goal.step", id=1, grant=32),
            "goal replan 1 9": dict(op="goal.replan", id=1, version=9),
            f"goal replan 32 {2**63-1}": dict(op="goal.replan", id=32, version=2**63-1),
        }
        for kind in ("process", "network", "device"):
            examples[f"resource status {kind}"] = dict(op="resource.status", kind=kind)
        for line, expected in examples.items():
            with self.subTest(line=line):
                self.assertEqual(agent_cli.parse("paos " + line + "\r\n", domain=True), expected)
                with self.assertRaises(ValueError):
                    agent_cli.parse(line)
                for actor in ("alpha", "beta"):
                    with self.assertRaises(ValueError):
                        agent_cli.parse(f"as {actor} {line}", domain=True)

    def test_malformed_requests_never_reach_writer(self):
        lines = ["resource status", "resource status network eth0", "resource status devices",
                 "resource status PROCESS", "resource status ../proc", "resource status all",
                 "goal step 1 33", f"goal replan 1 {2**63}", "goal replan 1 -1"]
        for op in ("step", "replan"):
            for args in ("1", "33 1", "00 1", "1 +1", "1 01", "0 1", "1 0", "1 2 3", "1.0 1"):
                lines.append(f"goal {op} {args}")
        dispatch = Mock()
        output = io.StringIO()
        agent_cli.console(dispatch, io.StringIO("\n".join(lines + ["goal step 1 2"])), output, domain=True)
        dispatch.assert_not_called()
        self.assertEqual([json.loads(line) for line in output.getvalue().splitlines()],
                         [dict(ok=False, error="invalid")] * (len(lines) + 1))

    def test_no_implicit_step_or_retry(self):
        row = dict(id=1, status="paused", tasks=[1], superseded=[2], version=2)
        dispatch = Mock(side_effect=[dict(ok=True, data=row), OSError()])
        output = io.StringIO()
        agent_cli.console(dispatch, io.StringIO("help\ngoal replan 1 2\ngoal step 1 4\n"),
                          output, domain=True)
        help_reply, updated, error = map(json.loads, output.getvalue().splitlines())
        self.assertIn("goal replan ID VERSION", help_reply["data"]["commands"])
        self.assertEqual(updated, dict(ok=True, data=row))
        self.assertEqual(error, dict(ok=False, error="uncertain"))
        self.assertEqual(dispatch.call_args_list, [call(dict(op="goal.replan", id=1, version=2)),
                                                   call(dict(op="goal.step", id=1, grant=4))])
