"""Runner regression and deadline tests, no live model. / 启动器和计时回归，不调用真实模型。"""
from contextlib import ExitStack, redirect_stderr
from io import StringIO
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from . import run


class RunnerTests(unittest.TestCase):
    def test_no_boot_injection(self):
        for role, args in (("desktop", run.lab.desktop_command(10, 11, 12)),
                           ("edge", run.lab.fabric.command("edge", 10, [11], 12, 13))):
            cmd = " ".join(run.native_args(args, role))
            for forbidden in ("-fw_cfg", "peer.key", "opt/paos/", "user,id=", "hostfwd"):
                self.assertNotIn(forbidden, cmd)
            self.assertEqual("usb-kbd" in cmd, role == "desktop")
            self.assertIn("socket,id=port,fd=11", cmd)
            self.assertIn("readonly=on,file=/proc/self/fd/10", cmd)

    def test_explicit_permissions(self):
        self.assertEqual(run.schedule("once", True), ("9", "ret", "9", "q"))
        self.assertEqual(run.schedule("once", False), ("9", "a", "y", "ret", "9", "q"))
        self.assertEqual(run.schedule("smoke", False)[-3:], ("r", "ret", "q"))
        self.assertEqual(run.schedule("endurance", False).count("ret"), 49)
        self.assertEqual(run.SPAN, 28800)
        with self.assertRaises((ValueError, RuntimeError)):
            run.schedule("unknown", True)

    def test_no_secrets_in_build(self):
        with TemporaryDirectory() as tmp:
            bundle = Path(tmp).resolve()
            state = bundle / "private"
            with self.assertRaises((ValueError, RuntimeError)):
                run.run(bundle, "0"*64, Path("/bin/false"), state, approve=True, fresh=True)
            self.assertFalse(state.exists())

    def test_reader(self):
        with TemporaryDirectory() as tmp:
            bundle = Path(tmp).resolve()
            cli = bundle / "cli"
            cli.write_bytes(b"reviewed")
            cli.chmod(0o700)
            entry = (sha256(cli.read_bytes()).hexdigest() + "  ./bin/paos\n").encode()
            artifacts = {}
            for name in ("full", "edge"):
                (bundle / name).mkdir()
                key = name + "/components.sha256"
                (bundle / key).write_bytes(entry)
                artifacts[key] = dict(sha256=sha256(entry).hexdigest())
            run.check_reader(cli, bundle, artifacts)
            cli.write_bytes(b"replacement")
            with self.assertRaises((ValueError, RuntimeError)):
                run.check_reader(cli, bundle, artifacts)

    def trial(self, mode="endurance"):
        obj = run.Trial(self.enterContext(ExitStack()), None, None, {}, mode,
                        dict(boots=0, completed=0, allowed=False, devices={}))
        obj.stage.update(edge="ready", desktop="ready")
        obj.deadline = run.time.monotonic() + obj.COLLECT_SECONDS
        obj.micro = Mock()
        obj.micro.poll.return_value = None
        obj.guests = {"desktop": obj.micro}
        obj.control["desktop"] = Mock()
        return obj

    def test_pre_ready_assistant_failure(self):
        trial = self.trial()
        trial.stage["desktop"] = "init"
        failure = "RESIDENT FAIL assistant-157 RuntimeError"
        with self.assertRaises(run.AssistantStartupError) as caught:
            trial.react("desktop", failure)
        self.assertEqual(str(caught.exception), "")
        self.assertIsNone(caught.exception.code)
        with self.assertRaises(run.AssistantStartupError):
            trial.react("desktop", "RESIDENT FAIL assistant-000157 RuntimeError")
        for role, stage, data in (("desktop", "ready", failure), ("edge", "init", failure),
                                  ("desktop", "init", failure + " extra")):
            trial.stage[role] = stage
            with self.assertRaises(RuntimeError) as generic:
                trial.react(role, data)
            self.assertNotIsInstance(generic.exception, run.AssistantStartupError)

    def test_direct_boot_code_never_accepts_extra_payload(self):
        trial = self.trial()
        trial.stage["desktop"] = "init"
        for code in (set(run._STARTUP_CODES.values()) - {None}) | {"ASSISTANT_UNKNOWN"}:
            with self.assertRaises(run.AssistantStartupError) as caught:
                trial.react("desktop", "RESIDENT FAIL " + code)
            self.assertEqual(caught.exception.code, code)
            with self.assertRaises(RuntimeError) as malformed:
                trial.react("desktop", "RESIDENT FAIL " + code + " private")
            self.assertNotIsInstance(malformed.exception, run.AssistantStartupError)
            self.assertNotIn("private", str(malformed.exception))

    def test_history_requires_exact_ack_and_does_not_advance_task(self):
        trial = self.trial("smoke")
        trial.index = trial.keys.index("o")
        trial.completed = 2
        trial.allowed = True
        with patch.object(run.lab, "press"), patch.object(trial, "screen"):
            trial.advance("PAGE-9")
            for bad in ("2 2", "0 2", "1 3", "1 2 extra"):
                with self.assertRaises((ValueError, RuntimeError)):
                    trial.react("desktop", "RESIDENT HISTORY " + bad)
            for number in (1, 2, 2):
                trial.react("desktop", f"RESIDENT HISTORY {number} 2")
            self.assertEqual(trial.pending, "REVOKED")
            self.assertEqual(trial.completed, 2)
            self.assertTrue(trial.allowed)
            self.assertFalse(trial.stamps)

    def test_pre_ready_codes_match_worker_and_only_before_ready(self):
        from ..resident import assistant

        trial = self.trial()
        kinds = ("LaunchFailure", "ReadyTimeout", "WorkerExited", "BookExit", "FixtureExit",
                 "RatingExit", "ReceiptMismatch", "WorkerIOFailure", "BalanceFailure")
        self.assertEqual(set(run._STARTUP_CODES), {"RuntimeError", *kinds})
        for kind in kinds:
            failure = f"RESIDENT FAIL assistant-843217 {kind}"
            trial.stage["desktop"] = "init"
            with self.assertRaises(run.AssistantStartupError) as caught:
                trial.react("desktop", failure)
            exc = caught.exception
            self.assertEqual(exc.args, ())
            self.assertEqual(exc.code, assistant.failure_code(getattr(assistant, kind)()))
            self.assertNotIn("843217", repr(exc))
            for role, stage in (("edge", "init"), ("desktop", "usb"), ("desktop", "ready"),
                                ("desktop", "stop"), ("desktop", "exit")):
                trial.stage[role] = stage
                with self.assertRaises(RuntimeError) as generic:
                    trial.react(role, failure)
                self.assertNotIsInstance(generic.exception, run.AssistantStartupError)
                self.assertNotIn("843217", str(generic.exception))

    def test_only_exact_startup_diagnostics(self):
        trial = self.trial()
        trial.stage["desktop"] = "init"
        for detail in ("assistant-10 DecisionTimeout", "assistant-11 DecisionExit",
                       "assistant-99 OSError", "assistant-5 AssistantError",
                       "assistant-2 ReadyTimeout private", "assistant-1 ReadyTimeout\n",
                       "assistant-1234567 BookExit", "assistant- RatingExit",
                       "assistant-４ FixtureExit", "guest-15 WorkerExited"):
            with self.assertRaises(RuntimeError) as caught:
                trial.react("desktop", "RESIDENT FAIL " + detail)
            self.assertNotIsInstance(caught.exception, run.AssistantStartupError)
            self.assertNotIn(detail, str(caught.exception))

    def test_host_diagnostic_never_echoes_serial(self):
        trial = self.trial()
        trial.stage["desktop"] = "init"
        for kind, code in (("ReadyTimeout", "ASSISTANT_READY_TIMEOUT"), ("RuntimeError", None),
                           ("Unknown private", None)):
            def fail(**kwargs):
                trial.react("desktop", f"RESIDENT FAIL assistant-843217 {kind}")

            output = StringIO()
            args = ["test", "bundle", "pin", "cli", "root", "--approve"]
            with (patch.object(run, "run", side_effect=fail) as invoke,
                  patch.object(run.sys, "argv", args), patch.object(run.os, "umask"),
                  redirect_stderr(output)):
                self.assertEqual(run.main(), 1)
                invoke.assert_called_once()
            diagnostic = output.getvalue()
            self.assertNotIn("843217", diagnostic)
            self.assertNotIn("private", diagnostic)
            self.assertNotIn("RESIDENT", diagnostic)
            if code:
                self.assertIn(code, diagnostic)
                self.assertNotIn(kind, diagnostic)
            else:
                self.assertNotIn("ASSISTANT_", diagnostic)

    def test_wait_is_not_evidence(self):
        trial = self.trial()
        trial.first, trial.completed, trial.index = 0, 1, 3
        trial.micro.poll.return_value = 1
        with patch.object(run.time, "monotonic", return_value=0), patch.object(run.lab, "press") as press:
            with self.assertRaises((ValueError, RuntimeError)):
                trial.advance("DONE")
            press.assert_not_called()

    def test_deadline_blocks_late_keys(self):
        for end, times in ((600, [0]), (601, [0, 600, 601]), (601, [0, 598, 598, 602, 602])):
            trial = self.trial()
            trial.first, trial.completed, trial.index, trial.deadline = 0, 1, 3, end
            with (patch.object(run.time, "monotonic", side_effect=times),
                  patch.object(run.time, "sleep"), patch.object(run.lab, "press") as press):
                with self.assertRaises(RuntimeError):
                    trial.advance("DONE")
                press.assert_not_called()
                self.assertEqual(trial.index, 3)

    def test_reconnect_does_not_send_after_wait_timeout(self):
        trial = self.trial("reconnect")
        trial.control["edge"] = Mock()
        trial.completed, trial.index, trial.deadline = 1, 3, 5
        with (patch.object(run.time, "monotonic", side_effect=[0, 1, 1, 5]),
              patch.object(run.time, "sleep") as sleep, patch.object(run.lab, "press") as press):
            with self.assertRaises(RuntimeError):
                trial.advance("DONE")
            sleep.assert_called_once_with(4)
            press.assert_not_called()

    def test_qmp_refuses_expired_dispatch_and_fragmented_response(self):
        stack = self.enterContext(ExitStack())
        host, peer = run.lab.fabric.pair(stack)
        peer.sendall(b'{"QMP":{}}\n{"id":"qmp_capabilities","return":{}}\n')
        control = run.lab.fabric.Control(stack, host)
        self.assertIn(b"qmp_capabilities", peer.recv(4096))
        control.deadline = 12
        with patch.object(run.time, "monotonic", return_value=12), self.assertRaises(RuntimeError):
            control.execute("send-key")
        peer.setblocking(False)
        self.assertRaises(BlockingIOError, peer.recv, 1)
        peer.sendall(b'{"event":')
        with patch.object(run.time, "monotonic", side_effect=[11, 12]), self.assertRaises(RuntimeError):
            control.read()

    def test_incomplete_endurance(self):
        trial = self.trial()
        trial.index = len(trial.keys)
        trial.stage.update(edge="exit", desktop="exit")
        trial.paired = trial.found = 1
        trial.collect = Mock()
        trial.stamps = list(range(49))
        trial.span_ms = 48
        with self.assertRaises((ValueError, RuntimeError)):
            trial.observe()
        trial.stamps = [i * 600000 for i in range(49)]
        trial.span_ms = trial.stamps[-1]
        self.assertEqual(trial.observe()["span_ms"], 28800000)
        trial.stamps[5] += 130000
        with self.assertRaises((ValueError, RuntimeError)):
            trial.observe()

    def test_wrong_peer_count_and_health(self):
        trial = self.trial("once")
        for role, line in (("edge", "RESIDENT PEER DONE 42"),
                           ("edge", "UNIFIED EDGE HEALTH 1 UNAVAILABLE"),
                           ("desktop", "UNIFIED PEER FOUND")):
            with self.assertRaises((ValueError, RuntimeError)):
                trial.react(role, line)
