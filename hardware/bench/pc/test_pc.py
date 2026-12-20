"""Candidate refusal and interaction tests. / 候选镜像拒绝路径与交互测试。"""
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest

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

    def test_reject_wrong_keyboard_or_extra_report(self):
        for line in (run.record("no_keys"), run.record("summary") + b"unexpected"):
            with self.assertRaises(run.Failure):
                run.expect(SimpleNamespace(raw_serial=lambda: line),
                           SimpleNamespace(poll=lambda: None), 0, ["summary"])

    def test_builder_rejects_block_or_network_config(self):
        kernel = self.work / "kernel"
        kernel.mkdir()
        (kernel / "bzImage").write_bytes(b"test")
        config = (HERE.parents[1] / "probe/probe.config").read_text()
        config += "".join(f"CONFIG_{flag}=y\n" for flag in
                          "X86_64 EFI EFI_STUB INPUT_EVDEV USB_HID USB_XHCI_PCI DEVTMPFS".split())
        for flag in ("BLOCK", "NET"):
            (kernel / "x86.config").write_text(config + f"CONFIG_{flag}=y\n")
            out = self.work / flag
            result = subprocess.run(["bash", HERE / "image.sh", kernel, out], timeout=20)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((out / "bench.img").exists())
