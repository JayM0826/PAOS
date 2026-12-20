"""Candidate refusal and interaction tests. / 候选镜像拒绝路径与交互测试。"""
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from . import run


HERE = Path(__file__).resolve().parent


class Bench(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.work = Path(tmp.name)
        cls.init = cls.work / "bench"
        subprocess.run(["gcc", "-Wall", "-Wextra", "-Werror", "-DBENCH_TEST",
                        HERE / "bench.c", "-o", cls.init], check=True, timeout=30)

    def events(self, inputs):
        return subprocess.run([self.init], input=inputs, cwd=self.work,
                              check=True, capture_output=True, timeout=5)

    def test_summary_redacts_untrusted_values(self):
        path = self.work / "firmware/efi/fw_platform_size"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"64\nIDENTIFIER\n")
        output = self.events(b"")
        self.assertIn(b"efi64=0", output.stdout)
        self.assertNotIn(b"IDENTIFIER", output.stdout + output.stderr)
        self.assertIn(b"BENCH CANDIDATE", output.stderr)
        self.assertNotIn(b"PAOS_LAB", output.stderr)

    def test_ignore_repeats_release_nonkeys_and_unconfirmed_stop(self):
        # KEY_Y without KEY_Q, ABS, key repeat, key release, arbitrary key.
        # 未确认时的 Y、非按键、重复、释放、其他按键。
        self.assertEqual(self.events(b"1 21 1\n3 16 1\n1 16 2\n1 16 0\n1 30 1\n").stdout,
                         self.events(b"").stdout)

    def test_cancel_and_final_stop(self):
        # H R Q R N Q Y R / 确认时忽略 R，终止后不再交互。
        output = self.events(b"".join(f"1 {key} 1\n".encode()
                                     for key in (35, 19, 16, 19, 49, 16, 21, 19)))
        states = [line.split()[1] for line in output.stdout.splitlines() if line]
        self.assertEqual(states, [b"page=" + p for p in
                                  b"summary guide summary confirm summary confirm stopped".split()])

    def test_reject_lab_and_mixed_mode(self):
        marker = b"set paos_mode=PAOS_BENCH_CANDIDATE\n"
        run.check_mode(marker * 2)
        for data in (b"PAOS_LAB", marker, marker * 2 + b"PAOS_LAB", marker * 3):
            with self.assertRaises(run.Failure):
                run.check_mode(data)

    @patch.object(run.time, "sleep")
    def test_late_keyboard_anchors(self, sleep):
        process = SimpleNamespace(poll=lambda: None)
        vm = Mock()
        vm.raw_serial.return_value = b"BdsDxe: starting Boot0001"
        deadline = run.time.monotonic() + 60
        self.assertEqual(run.late_keyboard(vm, process, deadline), "after_ovmf_handoff")
        vm.qmp.assert_called_once_with("device_add", driver="usb-kbd", bus="xhci.0", id="keyboard")
        vm.raw_serial.return_value = b""
        vm.qmp.return_value = [dict(device="usb", stats=dict(rd_bytes=2 << 20, wr_bytes=0))]
        self.assertEqual(run.late_keyboard(vm, process, deadline), "after_usb_2mib")
        sleep.assert_called_with(2)
        vm.qmp.return_value[0]["stats"]["wr_bytes"] = 1
        with self.assertRaises(run.Failure):
            run.late_keyboard(vm, process, deadline)
        vm.raw_serial.return_value = run.record("no_keys")
        with self.assertRaises(run.Failure):
            run.late_keyboard(vm, process, deadline)

    def test_fixed_failure_categories(self):
        self.assertEqual(run.mismatch(["summary"], run.record("no_keys")),
                         "observer missing controls after stage 0")
        self.assertNotIn("PRIVATE", run.mismatch(["summary"], b"\nPAOS_PRIVATE"))
        self.assertNotIn("PRIVATE", run.mismatch(["summary"], run.record("summary") + b"PRIVATE"))

    def test_reject_wrong_keyboard_or_extra_report(self):
        for line in (run.record("no_keys"), run.record("summary") + b"unexpected",
                     b"\nPAOS_PROBE_1\n" + run.record("summary"),
                     b"\nPAOS_LAB\n" + run.record("summary")):
            with self.assertRaises(run.Failure):
                run.expect(SimpleNamespace(raw_serial=lambda: line),
                           SimpleNamespace(poll=lambda: None), 0, ["summary"])

    @unittest.skipIf(os.geteuid() == 0, "builder requires an ordinary account")
    def test_builder_rejects_block_or_network_config(self):
        kernel = self.work / "kernel"
        kernel.mkdir()
        (kernel / "bzImage").write_bytes(b"test")
        config = (HERE.parents[1] / "probe/probe.config").read_text()
        config += "".join(f"CONFIG_{flag}=y\n" for flag in
                          "X86_64 EFI EFI_STUB INPUT_EVDEV USB_HID USB_XHCI_PCI DEVTMPFS".split())
        # A positive control must reach compilation. / 对照组须实际到达编译步骤。
        gcc = self.work / "gcc"
        gcc.write_text('#!/bin/sh\n: > "$STAMP"\nexit 78\n')
        gcc.chmod(0o700)
        for flag in ("control", "BLOCK", "NET"):
            extra = "" if flag == "control" else f"CONFIG_{flag}=y\n"
            (kernel / "x86.config").write_text(config + extra)
            out = self.work / flag
            stamp = self.work / f"{flag}.stamp"
            env = dict(os.environ, PATH=f"{self.work}:{os.defpath}", STAMP=str(stamp))
            result = subprocess.run(["bash", HERE / "image.sh", kernel, out], env=env, timeout=20)
            self.assertEqual(result.returncode, 78 if flag == "control" else 1)
            self.assertEqual(stamp.exists(), flag == "control")
            self.assertFalse((out / "bench.img").exists())
