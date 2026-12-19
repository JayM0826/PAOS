"""Synthetic PC SYSTEM acceptance records. / 离线测试，不启动虚拟机。"""
from contextlib import contextmanager, redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from PIL import Image

if __package__:
    from . import system_probe as probe
else:
    import system_probe as probe


FIRST = "PC SYSTEM ms=6720 interfaces=0 mounts=0 swaps=0 state_kib=65536"
FRESH = FIRST.replace("6720", "7490")
SOURCE = dict(firmware_sha256="a" * 64, initial_vars_sha256="b" * 64, usb_bytes_read=512)


def screen(x=None, lines=8):
    frame = Image.new("RGB", (800, 600))
    if x is None:
        for i in range(lines):
            frame.paste("white", (0, 20*i, 260, 20*i + 9))
    else:
        frame.paste((10, 230, 190), (48, 96, 748, 128))
        frame.paste("white", (x, 150, x + 30, 190))
    return frame


def replay():
    vm = Mock(mode="PC GUI")
    vm.final_stats = [dict(device="usb", stats=dict(rd_operations=2, wr_operations=0))]
    vm.steps = ["PC GUI", FIRST, "PC GUI", FRESH, "PC GUI", FRESH, "PC TEXT", FRESH]
    vm.wait.side_effect = iter(vm.steps)
    vm.shot.side_effect = [screen(60), screen(120), screen(120), screen(240), screen()]
    vm.lines.return_value = ["firmware", probe.boot.EFI, probe.protection.BEGIN, "PC READY",
                             "PC GUI", "PC HOME", *vm.steps, "PC STOP", probe.protection.END]
    return vm


class SystemProbe(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(probe.boot, "source_evidence", return_value=SOURCE))
        # Font rendering is checked in QEMU. / 实际字形由仿真冷启动核对。
        self.glyphs = self.enterContext(patch.object(probe.visual, "displayed"))

    def test_english_chinese_and_text(self):
        vm = replay()
        data = probe.exercise(vm)
        self.assertEqual(data, dict(SOURCE, keys="4rltq", languages=["en", "zh"], resolution=[800, 600],
                                    samples=[probe.sample(FIRST), probe.sample(FRESH)], text_navigation=True,
                                    shutdown="guest-shutdown", physical="not_run"))
        self.assertEqual([call.args[0] for call in vm.key.call_args_list], list("4rlt"))
        vm.shutdown.assert_called_once_with()
        labels = [call.args[1:] for call in self.glyphs.call_args_list]
        fields = [(0, 40, 286, 310, 36), (0, 400, 286, 310, 36),
                  (0, 40, 391, 310, 36), (65536, 400, 391, 310, 36)]
        en = [("Found", 677, 34, 75, 18), ("System status", 24, 190, 480, 26),
              ("Restricted account", 515, 188, 213, 18)]
        zh = [("已找到", 677, 34, 75, 18), ("系统状态", 24, 190, 480, 26),
              ("受限账户", 515, 188, 213, 18)]
        self.assertEqual(labels[1:], (en + fields) * 2 + zh + fields)

    def test_rejects_wrong_command_status_before_export(self):
        for language in ("Found", "已找到"):
            def check(frame, text, *position):
                if text == language:
                    raise RuntimeError("wrong command status")

            self.glyphs.side_effect = check
            with self.subTest(status=language), self.assertRaisesRegex(RuntimeError, "wrong command status"):
                probe.exercise(replay())

    def test_invalid_observations(self):
        for field in ("interfaces", "mounts", "swaps", "state_kib"):
            with self.subTest(field=field), self.assertRaises(RuntimeError):
                probe.sample(FIRST.replace(field + "=", field + "=1"))
        for value in ("0", "900001", "007", "-10"):
            with self.assertRaises(RuntimeError):
                probe.sample(FIRST.replace("6720", value))

    def test_stale_data_changed_snapshot_or_wrong_mode(self):
        for index, wrong in ((3, FIRST), (5, FIRST), (6, "PC GUI"), (7, FIRST), (7, "PC SYSTEM")):
            vm = replay()
            vm.steps[index] = wrong
            with self.subTest(index=index, wrong=wrong), self.assertRaises(RuntimeError):
                probe.exercise(vm)
        vm = replay()
        vm.lines.return_value.insert(-2, "PC READY")
        with self.assertRaises(RuntimeError):
            probe.exercise(vm)

    def test_rejects_stale_translation_and_missing_text(self):
        for zh, text in ((screen(120), screen()), (screen(240), screen(240)),
                         (screen(240), screen(lines=1))):
            vm = replay()
            vm.shot.side_effect = [screen(60), screen(120), screen(120), zh, text]
            with self.assertRaises(RuntimeError):
                probe.exercise(vm)
        self.glyphs.side_effect = RuntimeError("missing label")
        with self.assertRaises(RuntimeError):
            probe.exercise(replay())

    def test_export_only_three_frames_and_report(self):
        @contextmanager
        def fake_vm(image, scratch, label):
            vm = replay()
            frames = iter(vm.shot.side_effect)

            def capture(name):
                frame = next(frames)
                frame.save(scratch / (name + ".png"))
                return frame

            vm.shot.side_effect = capture
            (scratch / "system-serial.log").write_bytes(b"private")
            yield vm

        digest = probe.boot.digest
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            evidence = root / "evidence"
            evidence.mkdir()
            image = root / probe.boot.IMAGE
            with image.open("wb") as stream:
                stream.truncate(192 * probe.boot.LIMIT)
            with redirect_stdout(io.StringIO()), patch.object(
                    probe.boot, "digest", side_effect=lambda path: "c" * 64 if path == image else digest(path)):
                probe.run(image, evidence, fake_vm)
            self.assertEqual({f.name for f in evidence.iterdir()},
                             {"system-en.png", "system-zh.png", "system-text.png", "system.json"})
            report = json.loads((evidence / "system.json").read_bytes())
            self.assertEqual(report["image_sha256"], "c" * 64)
            expected = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in evidence.glob("*.png")}
            self.assertEqual(len(set(expected.values())), 3)
            self.assertEqual(report["screens_sha256"], expected)
            with self.assertRaises(RuntimeError):
                probe.run(image, evidence, fake_vm)
