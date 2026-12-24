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


class DomainCommands(unittest.TestCase):
    def test_commands_require_explicit_host_opt_in(self):
        table = {
            "identity list": {"op": "identity.list"},
            "identity rotate alpha": {"op": "identity.rotate", "actor": "alpha"},
            "grant list": {"op": "grant.list"},
            "grant issue beta file.protect demo 32 86400": {
                "op": "grant.issue", "actor": "beta", "cap": "file.protect",
                "name": "demo", "uses": 32, "seconds": 86400},
            "grant issue alpha file.inspect x1 1 1": {
                "op": "grant.issue", "actor": "alpha", "cap": "file.inspect",
                "name": "x1", "uses": 1, "seconds": 1},
            "grant issue beta memory.read 1 120": {
                "op": "grant.issue", "actor": "beta", "cap": "memory.read", "uses": 1, "seconds": 120},
            "grant revoke 32": {"op": "grant.revoke", "id": 32},
            "task access 128": {"op": "task.access", "id": 128},
            "task cancel 1": {"op": "task.revoke", "id": 1},
            "legacy status": {"op": "legacy.status"},
            "job list": {"op": "job.list"},
            "job cancel 128": {"op": "job.cancel", "id": 128},
            "job submit alpha 1": {"op": "job.submit", "actor": "alpha", "id": 1},
            "job submit beta 128 grant 32": {"op": "job.submit", "actor": "beta", "id": 128, "grant": 32},
        }
        for cmd, request in (
                ("service list", {"op": "service.list"}),
                ("task create file.inspect x", {"op": "task.create", "cap": "file.inspect", "name": "x"}),
                ("task create file.protect x", {"op": "task.create", "cap": "file.protect", "name": "x"}),
                ("task create memory.read", {"op": "task.create", "cap": "memory.read"}),
                ("task show 1", {"op": "task.show", "id": 1}),
                ("task receipt 128", {"op": "task.receipt", "id": 128}),
                ("task run 1", {"op": "task.run", "id": 1}),
                ("task run 128 grant 32", {"op": "task.run", "id": 128, "grant": 32})):
            table["as alpha " + cmd] = {"op": "agent.request", "actor": "alpha", "request": request}
        for cmd, expected in table.items():
            with self.subTest(command=cmd):
                self.assertEqual(agent_cli.parse("paos " + cmd + "\r\n", domain=True), expected)
                for disabled in (False, None, 1, "true"):
                    with self.assertRaises(ValueError):
                        agent_cli.parse(cmd, domain=disabled)

    def test_delegation_is_not_an_operator_prompt(self):
        for command in ("paos task run 1", "as beta task run 1", "help", "quit", "desktop", "job list",
                        "task approve 1", "task access 1", "task cancel 1", "task revoke 1", "file unprotect x",
                        "file put x y", "identity rotate beta", "grant issue beta memory.read 1 1",
                        "task list", "system status", "task show 1 grant 1", "task receipt 1 grant 1",
                        "task create memory.read grant 1", "task create file.inspect ../x"):
            with self.subTest(command=command), self.assertRaises(ValueError):
                agent_cli.parse("as alpha " + command, domain=True)

    def test_bad_arity_identity_and_numbers(self):
        cases = ["identity rotate", "grant issue alpha 1 2", "grant issue alpha memory.read x 1 1",
                 "grant issue beta file.protect 1 2", "grant issue beta file.inspect 2x 1 1",
                 "job submit alpha", "job submit beta 1 2", "job submit alpha 1 grant",
                 "task run 1 grant 1", "as alpha task run 1 grant 2 grant 3", "domain true",
                 "as beta task run 1;quit", "grant revoke 33", "task cancel 129", "task access 0", "job cancel 129",
                 "grant issue beta memory.read 33 1", "grant issue alpha memory.read 1 86401"]
        for actor in ("Alpha", "root", "user", "alpha beta", "beta1"):
            cases.extend([f"identity rotate {actor}", f"grant issue {actor} memory.read 1 1",
                          f"as {actor} task run 1", f"job submit {actor} 1"])
        for invalid in ("0", "-1", "+2", "01", "1.0", "１", "100000"):
            cases.extend([f"grant revoke {invalid}", f"job cancel {invalid}",
                          f"grant issue alpha memory.read {invalid} 1",
                          f"grant issue beta memory.read 1 {invalid}"])
        for start in ("as beta task run", "job submit alpha"):
            cases.extend([start + " 129", start + " 1 grant 33", start + " 1 grant 0"])
        for line in cases:
            with self.subTest(line=line), self.assertRaises(ValueError):
                agent_cli.parse(line, domain=True)

    def test_operator_file_text_is_never_a_command(self):
        value = "as beta task run 1 grant 2"
        for domain in (False, True):
            self.assertEqual(agent_cli.parse("file put demo " + value, domain=domain),
                             {"op": "file.put", "name": "demo", "text": value})

    def test_console_and_help_are_scoped_per_session(self):
        for domain in (True, False):
            dispatch = Mock(return_value={"ok": True, "data": []})
            source = io.StringIO("help\nas beta task run 1 grant 2\njob cancel 1")
            sink = io.StringIO()
            agent_cli.console(dispatch, source, sink, domain=domain)
            guide, reply, truncated = map(json.loads, sink.getvalue().splitlines())
            self.assertEqual("identity list" in guide["data"]["commands"], domain)
            self.assertEqual(truncated, {"ok": False, "error": "invalid"})
            if domain:
                dispatch.assert_called_once_with({"op": "agent.request", "actor": "beta",
                                                 "request": {"op": "task.run", "id": 1, "grant": 2}})
                self.assertEqual(reply, dispatch.return_value)
            else:
                dispatch.assert_not_called()
                self.assertEqual(reply, truncated)


class PackageCommands(unittest.TestCase):
    pin = "ab01" * 16
    app = "org.demo.stat"

    def test_operator_only_commands(self):
        target = f"{self.app} {self.pin}"
        table = {
            "pkg history 1": {"op": "pkg.history", "n": 1},
            "pkg history 128": {"op": "pkg.history", "n": 128},
            "pkg begin " + self.pin: {"op": "pkg.begin", "pin": self.pin},
            "pkg chunk 00": {"op": "pkg.chunk", "hex": "00"},
            "pkg chunk " + "fa" * 48: {"op": "pkg.chunk", "hex": "fa" * 48},
            "pkg remove " + target: {"op": "pkg.remove", "id": self.app, "pin": self.pin},
            "pkg run " + target: {"op": "pkg.run", "id": self.app, "pin": self.pin},
            "pkg run " + target + " file1": {"op": "pkg.run", "id": self.app,
                                            "pin": self.pin, "name": "file1"},
        }
        for verb in ("list", "history", "commit", "abort"):
            table["pkg " + verb] = {"op": "pkg." + verb}
        for command, request in table.items():
            with self.subTest(command=command):
                self.assertEqual(agent_cli.parse("paos " + command, domain=True), request)
                with self.assertRaises(ValueError):
                    agent_cli.parse(command)
                with self.assertRaises(ValueError):
                    agent_cli.parse("as alpha " + command, domain=True)

    def test_history_by_sequence_returns_one_record_without_rerun(self):
        recent = [dict(n=n, status="done") for n in range(113, 129)]
        earlier = dict(n=1, status="uncertain", reading=None, result=None)
        dispatch = Mock(side_effect=[dict(ok=True, data=recent), dict(ok=True, data=earlier)])
        sink = io.StringIO()
        agent_cli.console(dispatch, io.StringIO("help\npkg history\npaos pkg history 1\n"), sink, domain=True)
        guide, latest, record = map(json.loads, sink.getvalue().splitlines())
        self.assertIn("pkg history N", guide["data"]["commands"])
        self.assertEqual(latest["data"], recent)
        self.assertEqual(record["data"], earlier)
        self.assertEqual(dispatch.call_args_list, [call({"op": "pkg.history"}),
                                                   call({"op": "pkg.history", "n": 1})])

    def test_longest_run_fits_without_prefix(self):
        app = ".".join(["a" * 12] * 3)
        name = "z" * 12
        command = f"pkg run {app} {self.pin} {name}"
        self.assertEqual(len(command), 124)
        expected = {"op": "pkg.run", "id": app, "pin": self.pin, "name": name}
        self.assertEqual(agent_cli.parse(command + "    \r\n", domain=True), expected)
        with self.assertRaises(ValueError):
            agent_cli.parse("paos " + command, domain=True)

    def test_bad_package_fields(self):
        bad = ["pkg", "pkg begin", "pkg chunk", "pkg run", "pkg remove", "pkg list all",
               "pkg history 0", "pkg history 129", "pkg history 01", "pkg history +1", "pkg history 1 2",
               "pkg commit x", "pkg abort x", "pkg chunk ab cd", "pkg exec",
               f"pkg remove {self.app} {self.pin} x", f"pkg run {self.app} {self.pin} x y"]
        for chunk in ("f", "f" * 95, "ff" * 49, "0A", "gg", "00ff;quit", "００"):
            bad.append("pkg chunk " + chunk)
        for pin in (self.pin[:-1], self.pin + "1", self.pin.upper(), "g" * 64, "0x" + self.pin[2:]):
            bad.extend([f"pkg begin {pin}", f"pkg run {self.app} {pin}", f"pkg remove {self.app} {pin}"])
        for app in ("a.b", "a.b.c.d", "a..b", "a/b/c", "1.b.c", "a.b.C", "a.-.c", "a.b." + "c" * 13):
            bad.extend([f"pkg run {app} {self.pin}", f"pkg remove {app} {self.pin}"])
        for name in ("A", "../x", "3", "x" * 13):
            bad.append(f"pkg run {self.app} {self.pin} {name}")
        for command in bad:
            with self.subTest(command=command), self.assertRaises(ValueError):
                agent_cli.parse(command, domain=True)

    def test_chunk_order_no_commit_on_truncated_input(self):
        dispatch = Mock(return_value={"ok": True, "data": True})
        source = io.StringIO(f"help\npkg begin {self.pin}\npkg chunk 00\npkg chunk ab\npkg commit")
        sink = io.StringIO()
        agent_cli.console(dispatch, source, sink, domain=True)
        replies = list(map(json.loads, sink.getvalue().splitlines()))
        self.assertIn("pkg begin PIN", replies[0]["data"]["commands"])
        self.assertEqual(replies[-1], {"ok": False, "error": "invalid"})
        self.assertEqual(dispatch.call_args_list, [call({"op": "pkg.begin", "pin": self.pin}),
                                                   call({"op": "pkg.chunk", "hex": "00"}),
                                                   call({"op": "pkg.chunk", "hex": "ab"})])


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
