"""Offline session transcripts. No QEMU or guest launches.
离线重放会话记录，不启动虚拟机或来宾程序。
"""
from contextlib import contextmanager, redirect_stdout
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, call, patch

if __package__:
    from . import session_probe as probe
else:
    import session_probe as probe


def transcript():
    steps = []

    def receipt(i, status, reason, grants=1):
        count = i if i <= 8 else 8
        steps.append(f"PC RECEIPT id={i} status={status} dispatch={count} "
                     f"grants={grants} charges={count} reason={reason}")

    for i in range(1, 10):
        if i <= 3:
            if i > 1:
                steps.extend(["PC RESTART", f"PC SESSION pid=42 generation={i}", "PC READY",
                              "PC GUI", "PC HOME"])
            steps.extend(["PC GUI", f"PC TASKS ms={i * 1000} pid={50 + i} count=88"])
        if i == 9:
            receipt(i, "deny", "quota")
            steps.extend(["PC DENIED", "PC GUI", "PC HOME"])
            break
        receipt(i, "suggest", "system", 0 if i == 1 else 1)
        steps.extend(["PC SUGGEST", "PC GUI", "PC CONFIRM"])
        if i == 1:
            receipt(i, "allow", "confirmed")
            steps.extend(["PC READ count=1 source=/proc/meminfo", "PC GUI",
                          "PC RESULT id=1 ms=1250 total=4096 available=2432"])
        else:
            receipt(i, "cancel", "operator")
            steps.append("PC CANCEL")
            if i != 2:
                steps.extend(["PC GUI", "PC HOME"])
    return steps


def replay(steps=None):
    vm = Mock(mode="PC GUI")
    steps = transcript() if steps is None else steps
    vm.wait.side_effect = iter(steps)
    vm.lines.return_value = ["firmware", probe.boot.EFI, probe.protection.BEGIN, "",
                             "PC READY", "PC GUI", "PC HOME", *steps, "PC STOP", probe.protection.END]
    vm.final_stats = [dict(device="usb", stats=dict(rd_operations=2, wr_operations=0,
                                                    rd_bytes=1024, wr_bytes=0))]
    return vm


class SessionProbe(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(probe.boot, "source_evidence", return_value={"usb_bytes_read": 512}))
        self.display = self.enterContext(patch.object(probe.visual, "displayed"))
        self.frame = self.enterContext(patch.object(probe.visual, "frame"))

    def test_consumption_across_two_restarts_and_guest_shutdown(self):
        vm = replay()
        self.assertEqual(probe.exercise(vm), (1024, 42, [51, 52, 53]))
        actions = []
        for name, args, opts in vm.method_calls:
            if name == "key":
                actions.append(args[0])
            elif name == "qmp":
                self.assertEqual(args, ("send-key",))
                self.assertEqual(opts, {"keys": [{"type": "qcode", "data": "x"}], "hold-time": 70})
                actions.append("x")
        self.assertEqual("".join(actions), "2ayx2ax2" + "an" * 6 + "a")
        vm.shutdown.assert_called_once_with()
        self.assertEqual(vm.shot.call_args_list, [call(name) for name in
                         ("tasks-1", "confirm", "result", "home-2", "tasks-2", "home-3", "tasks-3")])
        observed = [event.args[1] for event in self.display.call_args_list]
        for value in (51, 52, 53, 4096, 2432, "Memory result", "Show memory usage?"):
            self.assertIn(value, observed)

    def test_no_reuse_replay_or_silent_service_replacement(self):
        good = "\n".join(transcript())
        for key, value in (
            ("pid=52", "pid=51"), ("pid=53", "pid=42"), ("ms=2000", "ms=1000"),
            ("pid=42 generation=3", "pid=44 generation=3"), ("generation=3", "generation=2"),
            ("PC RESTART", "PC STOP"), ("PC RESTART", "PC GUEST RETRY"),
            ("PC SESSION pid=42 generation=2", "PC SESSION unavailable"),
            ("PC READY", "PC TEXT"), ("PC RESULT id=1", "PC DEVICE id=1"),
            ("id=2 status=cancel", "id=2 status=allow"), ("PC CANCEL\nPC RESTART", "PC RESTART"),
            ("id=3 status=suggest", "id=1 status=suggest"), ("charges=3", "charges=1"),
            ("grants=1", "grants=2"), ("reason=quota", "reason=timeout"),
            ("status=deny dispatch=8", "status=suggest dispatch=9"),
            ("PC DENIED", "PC READ count=2 source=/proc/meminfo\nPC DENIED")):
            with self.subTest(change=value):
                self.assertIn(key, good)
                with self.assertRaises(RuntimeError):
                    probe.exercise(replay(good.replace(key, value, 1).splitlines()))

    def test_raw_log_and_usb_must_agree_until_poweroff(self):
        for bad in ("PC RESTART", "PC STOP", "PC READ count=2 source=/proc/meminfo"):
            vm = replay()
            vm.lines.return_value.insert(-2, bad)
            with self.subTest(extra=bad), self.assertRaises(RuntimeError):
                probe.exercise(vm)
        for field, value in (("rd_operations", 0), ("wr_operations", 1), ("rd_bytes", 511),
                             ("wr_bytes", 1), ("wr_bytes", False)):
            vm = replay()
            vm.final_stats[0]["stats"][field] = value
            with self.subTest(field=field, value=value), self.assertRaises((RuntimeError, ValueError)):
                probe.exercise(vm)
        vm = replay()
        vm.shutdown.side_effect = RuntimeError("shutdown")
        with self.assertRaisesRegex(RuntimeError, "shutdown"):
            probe.exercise(vm)

    def test_diagnostics_stay_private_and_modified_image_never_passes(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        image = root / probe.boot.IMAGE
        image.write_bytes(b"fixture")
        seen = []

        @contextmanager
        def fresh(path, scratch, label):
            self.assertEqual((path, label), (image, "session"))
            self.assertFalse(scratch.is_relative_to(root))
            seen.append(scratch)
            (scratch / "private.log").write_bytes(b"fixture")
            yield replay()

        with patch.object(probe.boot, "LIMIT", 1), patch.object(probe.boot, "regular", return_value=192), \
                redirect_stdout(io.StringIO()) as report:
            probe.run(image, fresh)
            self.assertEqual(report.getvalue(),
                f"PASS PC SESSION UEFI USB image_sha256={probe.boot.digest(image)} usb_bytes_read=1024 "
                "worker_pid=42 generations=2,3 ui_pids=51,52,53 dispatches=8 grants=1 charges=8 "
                "quota=denied guest-shutdown\n")
            with self.assertRaisesRegex(RuntimeError, "image changed"), \
                    redirect_stdout(io.StringIO()) as failure, \
                    patch.object(probe.boot, "digest", side_effect=["a" * 64, "b" * 64]):
                probe.run(image, fresh)
            self.assertFalse(failure.getvalue())
        self.assertEqual(list(root.iterdir()), [image])
        self.assertEqual(image.read_bytes(), b"fixture")
        self.assertEqual(len(seen), 2)
        self.assertFalse(any(path.exists() for path in seen))


if __name__ == "__main__":
    unittest.main()
