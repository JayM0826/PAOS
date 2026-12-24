"""The text client has no implicit authority. / 命令行客户端无隐式授权。"""
import io
import json
import unittest
from unittest.mock import Mock, call

from . import agent_cli


class Commands(unittest.TestCase):
    def test_command_table(self):
        table = {
            "file protected": {"op": "file.protected"},
            "file unprotect demo": {"op": "file.unprotect", "name": "demo"},
            "task create file.protect demo": {"op": "task.create", "cap": "file.protect", "name": "demo"},
            "desktop": {"op": "desktop"},
            "help": {"op": "help"},
            "quit": {"op": "quit"},
            "system status": {"op": "system.status"},
            "service list": {"op": "service.list"},
            "file list": {"op": "file.list"},
            "task list": {"op": "task.list"},
            "task create file.inspect a": {"op": "task.create", "cap": "file.inspect", "name": "a"},
            "task create file.inspect demo12345678": {
                "op": "task.create", "cap": "file.inspect", "name": "demo12345678"},
            "task create memory.read": {"op": "task.create", "cap": "memory.read"},
        }
        for verb in ("show", "approve", "run", "revoke", "receipt"):
            for value in (1, 128):
                table[f"task {verb} {value}"] = {"op": "task." + verb, "id": value}
        for command, expected in table.items():
            for prefix in ("", "paos  "):
                with self.subTest(command=command, prefix=prefix):
                    self.assertEqual(agent_cli.parse(prefix + command), expected)
                    self.assertEqual(agent_cli.parse(" " + prefix + command + " \r\n"), expected)

    def test_no_shell_or_alternate_spellings(self):
        invalid = [b"help", None, 0, " ", "paos", "paos paos help", "PAOS help", "\thelp",
                   "help\r", "help\x00", "help\nquit", "help\n\n", "file list && help",
                   "task create", "task create memory.read a", "task create file.inspect",
                   "file protect a", "file protected a", "file unprotect", "file unprotect ../a",
                   "file unprotect a b", "task create file.protect", "task create file.protect 1a",
                   "task create file.unprotect a", "task create file.protect a b",
                   "service list a", "file list /", "task create shell.run", "system shutdown",
                   "task approve 1 run", "task run", "task list 2", "task show 1;quit",
                   "task create file.inspect a --actor admin", "task show\u00a01"]
        invalid.extend("task create file.inspect " + name for name in
                       ("1a", "a.B", "A", "/tmp", "../a", "x/y", "a_b", "a" * 13, "中文", "$(id)"))
        invalid.extend("task run " + ident for ident in ("01", "0", "-1", "+1", "129", "１", "1.0"))
        for line in invalid:
            with self.subTest(line=line), self.assertRaises(ValueError):
                agent_cli.parse(line)

    def test_put_is_literal_and_bounded(self):
        for text in (" ", "x" * 80, " a  b ", "  task run 1; quit", "$HOME & | > %"):
            for prefix in ("", "paos "):
                request = agent_cli.parse(prefix + "file put demo " + text + "\r\n")
                self.assertEqual(request, {"op": "file.put", "name": "demo", "text": text})
        for line in ("file put a", "file put a ", "file put 1 x", "file put ../x a",
                     "file put x " + "x" * 81, "file put x 中文", "file put x a\tb", "desktop launch"):
            with self.subTest(line=line), self.assertRaises(ValueError):
                agent_cli.parse(line)

    def test_bound_and_crlf(self):
        for suffix in ("", "\n", "\r\n"):
            self.assertEqual(agent_cli.parse("help".ljust(128) + suffix), {"op": "help"})
            with self.assertRaises(ValueError):
                agent_cli.parse("help".ljust(129) + suffix)


class Console(unittest.TestCase):
    def session(self, text, dispatch):
        source = io.StringIO(text)
        sink = io.StringIO()
        agent_cli.console(dispatch, source, sink)
        self.assertFalse(source.closed or sink.closed)
        replies = sink.getvalue().splitlines()
        if replies:
            self.assertTrue(sink.getvalue().endswith("\n"))
        return [json.loads(line) for line in replies], source.read()

    def test_one_reply_per_line_and_local_quit(self):
        success = {"ok": True, "data": {"label": "内存\ncount"}}
        dispatch = Mock(return_value=success)
        replies, tail = self.session("paos help\r\n\npaos task show 1\nquit\ntask run 1", dispatch)
        dispatch.assert_called_once_with({"op": "task.show", "id": 1})
        dispatch.close.assert_not_called()
        self.assertEqual(len(replies), 4)
        self.assertIn("task create memory.read", replies[0]["data"]["commands"])
        self.assertTrue(replies[0]["data"]["zh"] and replies[0]["data"]["en"])
        self.assertEqual(replies[1:], [{"ok": False, "error": "invalid"}, success,
                                       {"ok": True, "data": {"quit": True}}])
        self.assertEqual(tail, "task run 1")

    def test_oversize_tail_never_dispatched(self):
        dispatch = Mock(return_value={"ok": True, "data": []})
        replies, _ = self.session("x" * 13000 + "task run 1\nfile list\n" + "y" * 400, dispatch)
        dispatch.assert_called_once_with({"op": "file.list"})
        bad = {"ok": False, "error": "invalid"}
        self.assertEqual(replies, [bad, dispatch.return_value, bad])

    def test_incomplete_commands(self):
        for text in ("task approve 1", "file put note x", "file unprotect note"):
            dispatch = Mock()
            self.assertEqual(self.session(text, dispatch)[0], [dict(ok=False, error="invalid")])
            dispatch.assert_not_called()

    def test_service_errors_pass_through(self):
        errors = [{"ok": False, "error": code}
                  for code in ("invalid", "denied", "unavailable", "uncertain", "full", "timeout")]
        dispatch = Mock(side_effect=errors)
        replies, _ = self.session("\n".join(["task approve 1"] * len(errors)) + "\n", dispatch)
        self.assertEqual(replies, errors)
        self.assertEqual(dispatch.call_count, len(errors))

    def test_no_retry_or_diagnostics_after_dispatch(self):
        for failure in (ValueError("private"), OSError("private"), None, {"ok": 1, "data": 1},
                        {"ok": False, "error": "private"}, {"ok": True, "data": float("nan")},
                        {"ok": False, "error": "invalid", "log": "private"}):
            dispatch = Mock(side_effect=[failure, {"ok": True, "data": None}])
            replies, _ = self.session("task run 1\ntask receipt 1\n", dispatch)
            self.assertEqual(replies, [{"ok": False, "error": "uncertain"}, {"ok": True, "data": None}])
            self.assertEqual(dispatch.call_args_list, [call({"op": "task.run", "id": 1}),
                                                       call({"op": "task.receipt", "id": 1})])

    def test_protection_receipt_requires_integer_one(self):
        for result in (1, 0, 2, True, 1.0, None, "1"):
            task = dict(cap="file.protect", status="done", result=result)
            for command, data in (("task receipt 1", task), ("task list", [task])):
                reply = dict(ok=True, data=data)
                replies, _ = self.session(command + "\n", Mock(return_value=reply))
                self.assertEqual(replies, [reply if type(result) is int and result == 1
                                           else dict(ok=False, error="uncertain")])

    def test_output_failure_stops_before_next_request(self):
        dispatch = Mock(return_value={"ok": True, "data": 1})
        sink = Mock()
        sink.flush.side_effect = BrokenPipeError()
        with self.assertRaises(BrokenPipeError):
            agent_cli.console(dispatch, io.StringIO("task run 1\ntask run 1"), sink)
        dispatch.assert_called_once_with({"op": "task.run", "id": 1})
