"""Runner regression and deadline tests, no live model. / 启动器和计时回归，不调用真实模型。"""
from contextlib import ExitStack, nullcontext, redirect_stderr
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

    def trial(self, mode="endurance", prior=0):
        obj = run.Trial(self.enterContext(ExitStack()), None, None, {}, mode,
                        dict(boots=prior, completed=prior, allowed=False, devices={}))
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

    def test_notes_scripted_round_trip(self):
        for mode, prior, edit in (("save-note", 0, (*"paos", "f6", "f7", "f7")),
                                  ("reopen-note", 1, ())):
            with self.subTest(mode=mode), patch.object(run.lab, "press") as press:
                self.assertRaises(RuntimeError, run.schedule, mode, True)
                trial = self.trial(mode, prior)
                trial.screen = Mock()
                trial.advance("READY")
                self.assertRaises(RuntimeError, trial.react, "desktop", "RESIDENT DESK notes private")
                self.assertEqual(press.call_count, 1)
                for _ in range(1 + len(edit)):
                    trial.react("desktop", "RESIDENT DESK notes")
                self.assertEqual(trial.screen.call_count, 2 + len(edit))
                for outcome in ("DESK home", "DESK closed", "CONFIRM", "ALLOWED",
                                f"DONE {prior+1} equal", "REVOKED"):
                    trial.react("desktop", "RESIDENT " + outcome)
                self.assertEqual(tuple(c.args[1] for c in press.call_args_list),
                                 ("f2", *edit, "esc", "esc", "a", "y", "ret", "r", "q"))
                self.assertFalse(trial.allowed)
                trial.react("edge", "UNIFIED PEER FOUND")
                trial.react("edge", "UNIFIED PEER PAIRED")
                trial.react("edge", "RESIDENT PEER DONE 1")
                for role in ("desktop", "edge"):
                    trial.react(role, "RESIDENT STOP")
                    trial.react(role, f"PAOS EXIT {role} 0")
                trial.collect = Mock()
                self.assertEqual(trial.observe()["tasks"], 1)
                trial.allowed = True
                self.assertRaises(RuntimeError, trial.observe)

    def test_document_scripts_require_exact_denial_and_reactivation(self):
        create = ("f8", "n", *"demo", "f6", *"paos", "f6", "f9", *("down",)*4, "d", "f8", "e")
        for mode, prior, prefix in (("save-file", 0, create), ("reopen-file", 1, ())):
            with self.subTest(mode=mode), patch.object(run.lab, "press") as press:
                self.assertRaises(RuntimeError, run.schedule, mode, True)
                trial = self.trial(mode, prior)
                trial.screen = Mock()
                trial.advance("READY")
                if prefix:
                    for _ in range(12):
                        trial.react("desktop", "RESIDENT DESK documents")
                    for _ in range(6):
                        trial.react("desktop", "RESIDENT DESK apps")
                    self.assertEqual(press.call_args.args[1], "f8")
                    self.assertRaises(RuntimeError, trial.react, "desktop", "RESIDENT DESK documents")
                    self.assertEqual(press.call_count, 19)
                    trial.react("desktop", "RESIDENT DESK apps")
                    trial.react("desktop", "RESIDENT DESK apps")
                self.assertRaises(RuntimeError, trial.react, "desktop", "RESIDENT DESK apps")
                for event in ("DESK documents", "DESK documents", "DESK home", "DESK closed",
                              "CONFIRM", "ALLOWED", f"DONE {prior+1} equal", "REVOKED"):
                    trial.react("desktop", "RESIDENT " + event)
                self.assertEqual(tuple(c.args[1] for c in press.call_args_list),
                                 (*prefix, "f8", "o", "esc", "esc", "a", "y", "ret", "r", "q"))
                self.assertFalse(trial.allowed)
                self.assertEqual(trial.pending, "STOP")

    def test_document_checker_matches_editor_and_rejects_wrong_reopen(self):
        from . import check_documents, desk, workspace

        files = {}
        store = Mock()
        store.load.side_effect = files.copy
        store.save.side_effect = files.__setitem__
        frames = {}
        for boot, mode in enumerate(("save-file", "reopen-file"), 1):
            session = desk.Desk(files=store)
            for index, key in enumerate(run.schedule(mode, False), 1):
                if key == "esc":
                    break
                self.assertTrue(session.handle(key))
                snapshot = session.snapshot([])
                name = f"{index:03d}-desk-{snapshot['app']}.ppm"
                frames[Path(f"launch-{boot:02d}") / name] = snapshot
        self.assertEqual(files, {"demo": "paos"})

        def visible(path):
            pixels = workspace.render(800, frames[path], {}, [])
            rgb = bytearray(800*600*3)
            for i in range(3):
                rgb[i::3] = pixels[2-i::4]
            return 800, rgb

        with patch.object(check_documents, "visible", side_effect=visible):
            check_documents.check(Path())
            frames[Path("launch-02/002-desk-documents.ppm")]["documents"]["text"] = "xxxx"
            self.assertRaises(ValueError, check_documents.check, Path())

    def test_window_only_redirects_launch_attempts_and_scopes_document_keys(self):
        keys = ["f8", "f6", "f7", "f9", "f8", "f1", "1", "esc", "esc", "q"]
        trial = self.interactive_trial(keys, "workspace")
        with patch.object(run.lab, "press") as press:
            trial.advance("READY")
            trial.react("desktop", "RESIDENT DESK documents")
            self.assertRaises(RuntimeError, trial.react, "desktop", "RESIDENT DESK apps")
            self.assertEqual(press.call_count, 2)
            for app in ("documents", "documents", "apps", "apps", "home", "apps", "home", "closed"):
                trial.react("desktop", "RESIDENT DESK " + app)
            self.assertEqual([c.args[1] for c in press.call_args_list], keys)
        for i, call in enumerate(trial.window.read.call_args_list):
            for key in ("f6", "f7"):
                self.assertEqual(key in call.args[1], 1 <= i <= 3)
        self.assertFalse(trial.allowed)
        self.assertFalse(list(trial.folder.iterdir()))

    def test_notes_keys_only_in_notes(self):
        trial = self.interactive_trial(["f2", "f6", "f7", "f7", "esc", "esc", "a", "n"])
        with patch.object(run.lab, "press"):
            trial.advance("READY")
            for outcome in (*("DESK notes",)*4, "DESK home", "DESK closed", "CONFIRM"):
                trial.react("desktop", "RESIDENT " + outcome)
        for i, call in enumerate(trial.window.read.call_args_list):
            for key in ("f6", "f7"):
                self.assertEqual(key in call.args[1], 1 <= i <= 4)

    def test_notes_require_correct_enrollment(self):
        from . import pc_preflight

        with TemporaryDirectory() as tmp, patch.object(pc_preflight, "verify_complete", return_value="pin"):
            base = Path(tmp).resolve()
            for mode, fresh in (("save-note", False), ("reopen-note", True),
                                ("save-file", False), ("reopen-file", True)):
                with self.assertRaisesRegex(RuntimeError, "enrollment|checkpoint"):
                    run.run(base / "build", "pin", base / "cli", base / "state",
                            approve=True, fresh=fresh, mode=mode)

    def test_launch_refuses_cutover_and_bad_reopen_before_opening_volumes(self):
        from . import cutover, pc_preflight

        with TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            root, bundle = base / "state", base / "bundle"
            bundle.mkdir()
            data = b'{"artifacts":{}}'
            pin = sha256(data).hexdigest()
            (bundle / "manifest.json").write_bytes(data)
            with run.locked(root, True):
                pass
            with (patch.object(pc_preflight, "verify_complete", return_value=pin),
                  patch.object(run, "check_reader"), patch.object(run, "prior") as prior,
                  patch.object(run.provision, "open_pair", side_effect=AssertionError) as opened):
                args = (bundle, pin, base / "cli", root)
                final = root / "demo-final.json"
                final.symlink_to("missing")
                with self.assertRaisesRegex(RuntimeError, "finalized demo"):
                    run.run(*args, approve=True)
                prior.assert_not_called()
                final.unlink()
                marker = root / "cutover.json"
                marker.symlink_to("missing")
                with self.assertRaisesRegex(RuntimeError, "reconciliation"):
                    run.run(*args, approve=True)
                prior.assert_not_called()
                marker.unlink()
                for boots, completed, allowed in ((1, 1, True), (1, 2, False), (2, 2, False)):
                    prior.return_value = dict(boots=boots, completed=completed, allowed=allowed)
                    with self.assertRaisesRegex(RuntimeError, "revoked checkpoint"):
                        run.run(*args, approve=True, mode="reopen-note")
                with patch.object(run, "DesktopWindow"):
                    prior.return_value = dict(boots=1, completed=1, allowed=False)
                    with self.assertRaisesRegex(RuntimeError, "workspace mode"):
                        run.run(*args, approve=True, mode="workspace")
                    prior.return_value = dict(boots=1, completed=513, allowed=False, workspace="0"*64)
                    with self.assertRaisesRegex(RuntimeError, "balance"):
                        run.run(*args, approve=True, mode="workspace")
                cutover._retired(root, prior.return_value).mkdir()
                with self.assertRaisesRegex(RuntimeError, "retired checkpoint"):
                    run.run(*args, approve=True)
                opened.assert_not_called()

    def test_showcase_round_trip(self):
        trial = self.trial("showcase")
        self.assertEqual(trial.COLLECT_SECONDS, 900)
        trial.screen = Mock()
        events = ("DESK home", *("DESK notes",)*5, "DESK home", "DESK closed",
                  "CONFIRM", "ALLOWED", "DONE 1 equal", "DESK insights", "DESK devices",
                  "DESK files", "DESK files", "DESK files", "DESK notes", "DESK home",
                  "DESK closed", "PAGE 9")
        with patch.object(run.lab, "press") as press:
            trial.advance("READY")
            for event in events:
                trial.react("desktop", "RESIDENT " + event)
            self.assertEqual(tuple(c.args[1] for c in press.call_args_list), run.SHOWCASE)
        self.assertEqual(trial.pending, "STOP")
        trial.react("edge", "UNIFIED PEER FOUND")
        trial.react("edge", "UNIFIED PEER PAIRED")
        trial.react("edge", "RESIDENT PEER DONE 1")
        for role in ("desktop", "edge"):
            trial.react(role, "RESIDENT STOP")
            trial.react(role, f"PAOS EXIT {role} 0")
        trial.collect = Mock()
        self.assertEqual(trial.observe()["tasks"], 1)

    def test_demo_rejects_wrong_application_and_private_payload(self):
        for mode in ("once", "showcase"):
            trial = self.trial(mode)
            trial.pending = "DESK home"
            with patch.object(run.lab, "press") as press:
                for payload in ("DESK notes", "DESK home private", "DESK home "):
                    with self.assertRaises(RuntimeError):
                        trial.react("desktop", "RESIDENT " + payload)
                if mode == "once":
                    self.assertRaises(RuntimeError, trial.react, "desktop", "RESIDENT DESK home")
                press.assert_not_called()

    def interactive_trial(self, keys, mode="interactive", prior=0):
        trial = self.trial(mode, prior)
        trial.window = Mock(closing=False)
        trial.window.read.side_effect = keys
        trial.folder = Path(self.enterContext(TemporaryDirectory()))
        trial.screen = lambda event: (trial.folder / f"{trial.index:03d}-{event.lower()}.ppm").touch()
        return trial

    def test_workspace_only_uses_explicit_operator_inputs(self):
        self.assertRaises(RuntimeError, run.schedule, "workspace", True)
        for prior in (0, 2):
            keys = ["a", "y", "ret", "r", "q"]
            trial = self.interactive_trial(keys, "workspace", prior)
            self.assertEqual(trial.keys, ())
            with patch.object(run.lab, "press") as press:
                trial.advance("READY")
                for outcome in ("CONFIRM", "ALLOWED", f"DONE {prior+1} equal", "REVOKED"):
                    trial.react("desktop", "RESIDENT " + outcome)
                self.assertEqual([c.args[1] for c in press.call_args_list], keys)
            self.assertFalse(trial.allowed)
            trial.react("edge", "UNIFIED PEER FOUND")
            trial.react("edge", "UNIFIED PEER PAIRED")
            trial.react("edge", "RESIDENT PEER DONE 1")
            for role in ("desktop", "edge"):
                trial.react(role, "RESIDENT STOP")
                trial.react(role, f"PAOS EXIT {role} 0")
            trial.collect = Mock()
            self.assertEqual(trial.observe()["tasks"], 1)
            self.assertFalse(list(trial.folder.iterdir()))

        trial = self.interactive_trial(["a", "", ""], "workspace", 2)
        with patch.object(run.lab, "press") as press:
            trial.advance("READY")
            trial.react("desktop", "RESIDENT CONFIRM")
            trial.react("desktop", "RESIDENT DENIED")
            self.assertEqual([c.args[1] for c in press.call_args_list], ["a", "n", "q"])
            self.assertEqual(trial.completed, 2)

    def test_reopen_requires_matching_save_note_evidence(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            dest = root / "launch-01"
            dest.mkdir(mode=0o700)
            state = dict(build="a"*64, allowed=False, boots=1, completed=1)
            data = dict(state, mode="save-note", tasks=1, reports=1, offsets_ms=[0],
                        pairings=1, denials=0, span_ms=0, health=2)
            path = dest / "evidence.json"
            for change in (dict(mode="workspace"), dict(mode="once"), dict(boots=True),
                           dict(tasks=0), dict(build="b"*64), dict(allowed=True), dict(extra=1)):
                run.write(path, dict(data, **change))
                self.assertRaises(RuntimeError, run._evidence, root, state, workspace=False)
                path.unlink()
            run.write(path, data)
            run._evidence(root, state, workspace=False)
            self.assertRaises(RuntimeError, run._evidence, root, state, workspace=False, mode="save-file")
            path.unlink()
            run.write(path, dict(data, mode="save-file"))
            run._evidence(root, state, workspace=False, mode="save-file")
            self.assertRaises(RuntimeError, run._evidence, root, state, workspace=False)

    def test_workspace_terminal_blocks_old_checkpoint(self):
        from . import pc_preflight

        with TemporaryDirectory() as tmp, ExitStack() as stack:
            base = Path(tmp).resolve()
            root, bundle = base / "state", base / "bundle"
            bundle.mkdir()
            artifacts = {role + "/" + run.IMAGE: {"sha256": "0"*64} for role in ("full", "edge")}
            artifacts["micro/indicator.elf"] = {"sha256": sha256(b"test").hexdigest()}
            data = run.json.dumps(dict(artifacts=artifacts)).encode()
            pin = sha256(data).hexdigest()
            (bundle / "manifest.json").write_bytes(data)
            pins = dict(desktop="1"*64, edge="2"*64)

            def fake(owner, name, **kwargs):
                return stack.enter_context(patch.object(owner, name, **kwargs))

            fake(pc_preflight, "verify_complete", return_value=pin)
            fake(run, "check_reader")
            fake(run, "DesktopWindow")
            fake(run.provision, "LaunchWindow")
            fake(run.provision, "create", return_value=pins)
            volumes = {role: stack.enter_context((base / role).open("xb")).fileno() for role in pins}
            opened = fake(run.provision, "open_pair", return_value=nullcontext(volumes))
            fake(run.lab, "snapshot")
            fake(run.lab, "firmware", return_value=b"test")
            fake(run, "digest", side_effect=[n*64 for n in "3456789a"])
            fake(run.Trial, "boot")
            fake(run.audit, "inspect_pair", side_effect=[
                dict(boots=n, completed=int(n >= 3), reports=int(n >= 3), allowed=n == 4)
                for n in range(1, 5)])

            def observe(trial):
                trial.devices.update(desktop="1"*16, edge="2"*16)
                trial.completed = int(trial.epoch >= 2)
                trial.allowed = trial.epoch == 3
                tasks = trial.completed - trial.prior
                return dict(mode=trial.mode, tasks=tasks, offsets_ms=[0]*tasks,
                            pairings=tasks, denials=0, span_ms=0, health=1)

            fake(run.Trial, "observe", new=observe)
            args = (bundle, pin, base / "cli", root)
            for i, mode in enumerate(("workspace", "interactive", "workspace"), 1):
                result = run.run(*args, approve=True, mode=mode, fresh=i == 1)
                self.assertEqual(result["publication"], "checkpoint.json")
                saved = run.prior(root, pin)
                self.assertEqual(saved["boots"], i)
                self.assertEqual(saved["completed"], int(i == 3))
                if i == 1:
                    # Offline renewal changes pins only. / 离线续期只变更卷摘要。
                    renewed = dict(saved, pins=dict(desktop="a"*64, edge="b"*64))
                    run.write(root / "renewed", renewed)
                    (root / "renewed").replace(root / "checkpoint.json")
                    self.assertEqual(run.prior(root, pin), renewed)
                for script in ("once", "reopen-note", "reopen-file", "smoke", "reconnect"):
                    with self.assertRaisesRegex(RuntimeError, "workspace mode"):
                        run.run(*args, approve=True, mode=script)
                path = root / f"launch-{i:02d}" / "evidence.json"
                data = path.read_bytes()
                path.write_bytes(data.replace(b'"health": 1', b'"health": 2'))
                self.assertRaises(RuntimeError, run.prior, root, pin)
                path.write_bytes(data)
            final = run.run(*args, approve=True, mode="workspace")
            self.assertEqual(final["publication"], "demo-final.json")
            self.assertEqual(saved, run.prior(root, pin))
            for mode in ("once", "workspace"):
                with self.assertRaisesRegex(RuntimeError, "finalized demo"):
                    run.run(*args, approve=True, mode=mode)
            self.assertEqual(opened.call_count, 4)

    def test_interactive_cancel_and_shutdown_without_task(self):
        trial = self.interactive_trial(["a", "", "f2", ""])
        self.assertEqual(trial.keys, ())
        with patch.object(run.lab, "press") as press:
            trial.advance("READY")
            for outcome in ("CONFIRM", "DENIED", "DESK notes", "DESK home", "DESK closed"):
                trial.react("desktop", "RESIDENT " + outcome)
            self.assertEqual([c.args[1] for c in press.call_args_list], ["a", "n", "f2", "esc", "esc", "q"])
            self.assertEqual(trial.window.read.call_args_list[1].args[1], ("y", "n"))
        self.assertFalse(list(trial.folder.iterdir()))
        trial.react("edge", "RESIDENT PEER DONE 0")
        for role in ("desktop", "edge"):
            trial.react(role, "RESIDENT STOP")
            trial.react(role, f"PAOS EXIT {role} 0")
        trial.collect = Mock()
        self.assertEqual(trial.observe()["tasks"], 0)
        trial.paired = trial.found = 1
        self.assertRaises(RuntimeError, trial.observe)

    def test_interactive_shutdown_reserve_and_limit(self):
        for index, seconds in ((200, 800), (3, 59)):
            trial = self.trial("interactive")
            trial.index = index
            trial.deadline = run.time.monotonic() + seconds
            with patch.object(run.lab, "press") as press:
                trial.advance("CONFIRM")
                trial.react("desktop", "RESIDENT DENIED")
                self.assertEqual([c.args[1] for c in press.call_args_list], ["n", "q"])

    def test_window_refuses_remote_or_missing_display(self):
        for name in ("", "example:0", "localhost:10.0", ":1;command", ":1.0 extra"):
            with patch.dict(run.os.environ, DISPLAY=name), ExitStack() as stack:
                self.assertRaises(RuntimeError, run.DesktopWindow, stack)

    def test_window_suppresses_held_and_queued_keys(self):
        window = object.__new__(run.DesktopWindow)
        window.held, window.released = set(), None
        window.value, window.keys = Mock(), ()
        key = Mock(keysym="y", state=0, keycode=29, time=1)
        window.press(key)
        window.keys = ("y", "n")
        window.press(key)
        key.time = 2
        window.release(key)
        window.press(key)
        window.value.set.assert_not_called()
        window.release(key)
        key.time = 3
        window.press(key)
        window.value.set.assert_called_once_with("y")

    def test_interactive_closing_from_history_resets_page(self):
        trial = self.trial("interactive")
        trial.page = 9
        with (patch.object(trial, "interactive_key", side_effect=["f1", "esc", "q"]),
              patch.object(run.lab, "press")):
            trial.advance("PAGE-9")
            trial.react("desktop", "RESIDENT DESK home")
            trial.react("desktop", "RESIDENT DESK closed")
            self.assertEqual(trial.page, 1)
            self.assertEqual(trial.pending, "STOP")

    def test_interactive_stops_at_comparison_cap_before_worker_denial(self):
        trial = self.interactive_trial(["a", "y"] + ["ret"] * 100)
        with patch.object(run.lab, "press") as press:
            trial.advance("READY")
            trial.react("desktop", "RESIDENT CONFIRM")
            trial.react("desktop", "RESIDENT ALLOWED")
            for number in range(1, 101):
                self.assertEqual(trial.pending, "DONE")
                trial.react("desktop", f"RESIDENT DONE {number} equal")
            self.assertEqual(trial.pending, "REVOKED")
            trial.react("desktop", "RESIDENT REVOKED")
            self.assertEqual([c.args[1] for c in press.call_args_list], ["a", "y"] + ["ret"] * 100 + ["r", "q"])
            self.assertEqual(trial.pending, "STOP")
            self.assertEqual(trial.completed, 100)
            self.assertEqual(trial.denied, 0)
            self.assertEqual(len(trial.stamps), 100)
            self.assertFalse(list(trial.folder.iterdir()))

    def test_workspace_timeout_close_or_quit_revokes_before_stop(self):
        for reason in ("timeout", "close", "quit"):
            trial = self.interactive_trial(["a", "y", "ret", "q" if reason == "quit" else ""], "workspace")
            with self.subTest(reason=reason), patch.object(run.lab, "press") as press:
                trial.advance("READY")
                trial.react("desktop", "RESIDENT CONFIRM")
                trial.react("desktop", "RESIDENT ALLOWED")
                trial.window.closing = reason == "close"
                trial.react("desktop", "RESIDENT DONE 1 equal")
                self.assertEqual(trial.pending, "REVOKED")
                trial.react("desktop", "RESIDENT REVOKED")
                self.assertFalse(trial.allowed)
                self.assertEqual(trial.pending, "STOP")
                self.assertEqual([c.args[1] for c in press.call_args_list], ["a", "y", "ret", "r", "q"])

    def test_workspace_last_task_revokes_and_full_ledger_allows_notes(self):
        trial = self.interactive_trial(["a", "y", "ret"], "workspace", 511)
        with patch.object(run.lab, "press"):
            trial.advance("READY")
            trial.react("desktop", "RESIDENT CONFIRM")
            trial.react("desktop", "RESIDENT ALLOWED")
            trial.react("desktop", "RESIDENT DONE 512 equal")
            self.assertEqual(trial.pending, "REVOKED")
            trial.react("desktop", "RESIDENT REVOKED")
            self.assertEqual(trial.pending, "STOP")
        full = self.interactive_trial(["f2"], "workspace", 512)
        self.assertEqual(full.interactive_key("READY"), "f2")
        self.assertTrue({"a", "ret"}.isdisjoint(full.window.read.call_args.args[1]))

    def test_demo_never_counts_or_retries_unexpected_denial(self):
        for mode in (*run.MODES, *run.DESK_MODES):
            trial = self.trial(mode)
            trial.allowed, trial.pending = True, "DONE"
            with self.subTest(mode=mode), patch.object(run.lab, "press") as press:
                self.assertRaises(RuntimeError, trial.react, "desktop", "RESIDENT DENIED")
                self.assertEqual((trial.completed, trial.denied, trial.stamps), (0, 0, []))
                press.assert_not_called()

    def test_interactive_empty_history_and_cancel_on_page_nine(self):
        trial = self.interactive_trial(["9", "o", "n", "a", "n", "q"])
        with patch.object(run.lab, "press"):
            trial.advance("READY")
            trial.react("desktop", "RESIDENT PAGE 9")
            for _ in range(2):
                self.assertEqual(trial.pending, "HISTORY 0 0")
                self.assertRaises(RuntimeError, trial.react, "desktop", "RESIDENT HISTORY 1 0")
                trial.react("desktop", "RESIDENT HISTORY 0 0")
            trial.react("desktop", "RESIDENT CONFIRM")
            trial.react("desktop", "RESIDENT DENIED")
            self.assertEqual(trial.pending, "STOP")
            self.assertEqual((trial.completed, trial.denied, trial.allowed), (0, 1, False))

    def test_interactive_expired_input_cannot_confirm_or_compare(self):
        for event, key, expiry, fallback in (("CONFIRM", "y", 20, "n"), ("READY", "ret", 120, "q"),
                                             ("READY", "ret", 10, "q")):
            with self.subTest(event=event, expiry=expiry), patch.object(run.time, "monotonic") as clock:
                clock.return_value = 0
                trial = self.interactive_trial([])
                trial.deadline = 70 if expiry == 10 else 900

                def late(path, keys, until):
                    self.assertEqual(until, expiry)
                    clock.return_value = expiry
                    return key

                trial.window.read.side_effect = late
                with patch.object(run.lab, "press") as press:
                    trial.advance(event)
                    press.assert_called_once_with(trial.control["desktop"], fallback)
                self.assertEqual(trial.closing, fallback == "q")
