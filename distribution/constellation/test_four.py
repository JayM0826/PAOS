"""Synthetic streams and archives only. / 仅为合成串口与归档测试。"""
from contextlib import nullcontext
from copy import deepcopy
import gzip
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch
import zlib

from PIL.PngImagePlugin import PngInfo
from distribution.constellation import four, machines, test_inventory, test_panel, test_run
from distribution.forge.test_record import firmware


ELF = firmware(diagnostics=False)


def wire(node):
    node.sent = []

    def send(line, *, before_write=None):
        if before_write is not None:
            machines.require(before_write() is None, "denied")
        node.sent.append(line)

    node.send.side_effect = send


def guests(available=20, pressure="NORMAL"):
    nodes = test_run.guests(available, pressure)
    for node in nodes.values():
        wire(node)
    return nodes


def controller(pressure="NORMAL"):
    context = MagicMock()
    node = context.__enter__.return_value
    wire(node)
    node.sha256 = machines.sha(ELF)
    node.receive.side_effect = ["READY MICRO", "ACK 1 " + pressure, "BYE MICRO"]
    return context


def fixture(available=20, pressure="NORMAL"):
    return four.Relay(guests=guests(available, pressure),
                      elf=Path("indicator.elf"), elf_sha256=machines.sha(ELF))


class Conversation(unittest.TestCase):
    def test_status_only_while_panel_absent(self):
        for available, pressure in ((20, "NORMAL"), (19, "LOW")):
            relay = fixture(available, pressure)
            context = controller(pressure)
            with patch.object(four, "Indicator", return_value=context) as start:
                outcome = relay.dialogue()
            start.assert_called_once_with(relay.elf)
            micro = context.__enter__.return_value
            self.assertEqual(micro.sent, ["SHOW 1 " + pressure, "STOP"])
            context.__exit__.assert_called_once_with(None, None, None)
            events = relay.events
            i = events.index(["desktop", "screen", "detached"])
            sample = f"SAMPLE 1 100 {available}"
            result = f"RESULT 1 100 {available} {pressure}"
            self.assertEqual(events[i+1:i+11], [
                ["micro", "rx", "READY MICRO"], ["edge", "tx", "READ 1"],
                ["edge", "rx", sample], ["server", "tx", sample], ["server", "rx", result],
                ["micro", "tx", "SHOW 1 " + pressure], ["micro", "rx", "ACK 1 " + pressure],
                ["micro", "tx", "STOP"], ["micro", "rx", "BYE MICRO"], ["desktop", "tx", result]])
            with patch.object(four, "Indicator", side_effect=AssertionError):
                replay = four.Relay(replay=events)
                self.assertEqual(replay.dialogue(), outcome)
                self.assertEqual(replay.receipt, {"task": 1, "status": pressure, "ack": "ACK 1 " + pressure})
            for node in relay.guests.values():
                node.shutdown.assert_called_once_with()

    def test_refusal_uncertainty_and_cleanup_failure_stop_delivery(self):
        for fault in ("ELF", "early", "ready", "timeout", "wrong", "denied", "bye", "exit"):
            relay, context = fixture(), controller()
            micro = context.__enter__.return_value
            if fault == "ELF":
                micro.sha256 = machines.sha(ELF + b"x")
            elif fault == "early":
                micro.quiet.side_effect = machines.Failure("early frame")
            elif fault == "exit":
                context.__exit__.side_effect = four.IndicatorFailure("abnormal emulator exit")
            else:
                rows = ["READY MICRO", "ACK 1 NORMAL", "BYE MICRO"]
                index, replacement = {"ready": (0, "READY EDGE"), "timeout": (1, TimeoutError()),
                                      "wrong": (1, "ACK 1 LOW"), "denied": (1, "DENIED"),
                                      "bye": (2, "ACK 1 NORMAL")}[fault]
                rows[index] = replacement
                micro.receive.side_effect = rows
            with self.subTest(fault=fault), patch.object(four, "Indicator", return_value=context), \
                    self.assertRaises((RuntimeError, ValueError, TimeoutError)):
                relay.dialogue()
            context.__exit__.assert_called_once()
            relay.guests["desktop"].send.assert_not_called()
            self.assertFalse(hasattr(relay, "receipt"))
            if fault in ("ready", "ELF", "early"):
                relay.guests["edge"].send.assert_not_called()
            if fault in ("timeout", "wrong", "denied"):
                self.assertEqual(micro.sent, ["SHOW 1 NORMAL"])

    def test_policy_precedes_sampling_and_server_validation_precedes_show(self):
        for fault in ("revoked", "inconsistent"):
            relay, context = fixture(), controller()
            session = four.Session()
            if fault == "revoked":
                session.revoke()
            else:
                relay.guests["server"].receive.side_effect = ["READY SERVER", "RESULT 1 100 20 LOW"]
            with self.subTest(fault=fault), patch.object(four, "Session", return_value=session), \
                    patch.object(four, "Indicator", return_value=context), \
                    self.assertRaises((machines.Failure, ValueError)):
                relay.dialogue()
            if fault == "revoked":
                self.assertEqual(relay.guests["edge"].sent, [])
            else:
                self.assertEqual(relay.guests["edge"].sent, ["READ 1"])
            context.__enter__.return_value.send.assert_not_called()
            relay.guests["desktop"].send.assert_not_called()

    def test_expiry_or_revocation_during_readiness_checks(self):
        for fault in ("expired", "revoked"):
            for trigger, target in (("READY MICRO", "edge"), ("SAMPLE 1 100 20", "server"),
                                    ("RESULT 1 100 20 NORMAL", "micro"), ("BYE MICRO", "desktop"),
                                    ("STORED 1", "restore"), ("RESTORED 1 100 20 NORMAL", "finish")):
                relay, context = fixture(), controller()
                desktop = relay.guests["desktop"]
                micro = context.__enter__.return_value

                def interrupt():
                    if relay.events[-1][2] == trigger:
                        if fault == "expired":
                            clock.return_value = 240_000_000_000
                        else:
                            relay.session.revoke()

                desktop.quiet.side_effect = interrupt
                with self.subTest(fault=fault, target=target), \
                        patch("time.monotonic_ns", return_value=0) as clock, \
                        patch.object(four, "Indicator", return_value=context), self.assertRaises(ValueError):
                    relay.dialogue()
                self.assertFalse(hasattr(relay, "receipt"))
                if target == "restore":
                    self.assertEqual([c.args[0] for c in desktop.key.call_args_list], ["s", "x"])
                elif target == "finish":
                    desktop.shutdown.assert_called_once()
                else:
                    node = micro if target == "micro" else relay.guests[target]
                    self.assertEqual(node.sent, [])

    def test_replay_rejects_misrouting_stale_duplicate_reordered_and_wrong_threshold(self):
        relay = fixture()
        with patch.object(four, "Indicator", return_value=controller()):
            relay.dialogue()
        rows = relay.events
        i = rows.index(["micro", "tx", "SHOW 1 NORMAL"])
        for invalid in (rows[:i] + rows[i+1:], rows[:i] + rows[i:i+2] + rows[i:],
                        rows[:i] + rows[i:i+2][::-1] + rows[i+2:], rows[:-1],
                        rows[:i] + [["edge", "tx", "SHOW 1 NORMAL"]] + rows[i+1:],
                        rows[:i+1] + [["micro", "rx", "ACK 2 NORMAL"]] + rows[i+2:],
                        rows[:i] + [["micro", "tx", "SHOW 1 100 20 NORMAL"]] + rows[i+1:],
                        [[r, op, v.replace("NORMAL", "LOW")] for r, op, v in rows]):
            with self.assertRaises((machines.Failure, ValueError)):
                four.Relay(replay=invalid).dialogue()


def screen(scene):
    # Add the phase dot to the synthetic 800x600 frames. / 为合成画面补上状态灯。
    frame = four.desktop.decode(test_run.screen(scene))
    if scene != "detached":
        color = {"ready": "#adbed3", "pending": "#83baff", "restored": "#57e1c5"}[scene]
        frame.paste(color, (632, 100, 640, 108))
    stream = BytesIO()
    frame.save(stream, format="PNG")
    return stream.getvalue()


class Evidence(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = Path(folder.name).resolve()
        self.images, self.elf, self.output = base / "images", base / "indicator.elf", base / "output"
        self.images.mkdir()
        self.output.mkdir()
        self.elf.write_bytes(ELF)
        kernel = bytearray(1536)
        kernel[0x1f1], kernel[0x1f4], kernel[0x236] = 1, 32, 1
        kernel[510:512], kernel[514:518] = b"\x55\xaa", b"HdrS"
        (self.images / "vmlinuz").write_bytes(kernel)
        for role in machines.ROLES:
            entries = test_inventory.guest(role)
            entries["init"] = (test_inventory.PRIVATE, (four.inventory.HERE / "init.sh").read_bytes())
            (self.images / (role + ".gz")).write_bytes(gzip.compress(test_inventory.newc(entries)))
        self.file = self.output / four.REPORT
        self.receipt = self.output / four.RECEIPT
        self.paths = (self.images, self.elf, self.output)

    def record(self, shutdown=None):
        nodes = guests()
        nodes["desktop"].capture.side_effect = screen
        nodes["desktop"].shutdown.side_effect = shutdown
        with patch.object(four.sys, "platform", "linux"), \
                patch.object(four.os, "geteuid", return_value=65534, create=True), \
                patch.object(machines, "fleet", return_value=nullcontext(nodes)), \
                patch.object(four, "Indicator", return_value=controller()), \
                patch.object(test_panel, "verify_frame") as glyphs:
            four.run(*self.paths)
        self.assertEqual(glyphs.call_count, 3)
        return json.loads(self.file.read_bytes())

    def reject(self):
        with self.assertRaises(machines.Failure):
            four.run(*self.paths, offline=True)

    def test_offline_cli_and_read_only(self):
        data = self.record()
        self.assertEqual(data["elf_sha256"], machines.sha(ELF))
        self.assertEqual(data["receipt_sha256"], machines.sha(self.receipt.read_bytes()))
        self.assertEqual(set(data["screens_sha256"]), four.SCREENS)
        before = {p: p.stat().st_mtime_ns for p in self.output.iterdir()}
        with patch.object(subprocess, "Popen", side_effect=AssertionError):
            checked, receipt, pngs = four.run(*self.paths, offline=True)
        self.assertEqual(checked, data)
        self.assertEqual(receipt, json.loads(self.receipt.read_bytes()))
        self.assertEqual(pngs, {p: (self.output / p).read_bytes() for p in four.SCREENS})
        result = subprocess.run([sys.executable, "-B", "-m", "distribution.constellation.four",
                                 "--check", *self.paths], capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"offline consistency only ACK 1 NORMAL", result.stdout)
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in self.output.iterdir()})

    def test_substitution_duplicate_fields_and_types(self):
        data = self.record()
        for update in ({"physical": "passed"}, {"extra": True}, {"receipt_sha256": "0"*64},
                       {"outcome": data["outcome"] | {"run": True}}):
            self.file.write_bytes(four.encode(data | update))
            self.reject()
        self.file.write_bytes(four.encode(data).replace(b'"run": 1', b'"run": 1, "run": 1'))
        self.reject()
        self.file.write_bytes(four.encode(data))
        self.elf.write_bytes(ELF + b"x")
        self.reject()
        self.elf.write_bytes(ELF)
        with (self.images / "vmlinuz").open("ab") as stream:
            stream.write(b"x")
        self.reject()

    def test_rehashed_receipt_and_swapped_frames(self):
        data = self.record()
        original = self.receipt.read_bytes()
        for bad in (original.replace(b"NORMAL", b"LOW"), original.replace(b"1", b"true"),
                    original.replace(b'"task": 1', b'"task": 1, "task": 1')):
            self.receipt.write_bytes(bad)
            self.file.write_bytes(four.encode(data | {"receipt_sha256": machines.sha(bad)}))
            self.reject()
        self.receipt.write_bytes(original)
        swapped = deepcopy(data)
        for a, b in (("ready", "pending"), ("pending", "ready")):
            (self.output / (a + ".png")).write_bytes(screen(b))
            swapped["screens_sha256"][a + ".png"] = data["screens_sha256"][b + ".png"]
        self.file.write_bytes(four.encode(swapped))
        self.reject()

    def test_rehashed_truncated_or_untrimmed_firmware_never_boots(self):
        data = self.record()
        for bad in (ELF[:52], ELF[:-1], firmware(diagnostics=True)):
            self.elf.write_bytes(bad)
            self.file.write_bytes(four.encode(data | {"elf_sha256": machines.sha(bad)}))
            self.reject()
        with tempfile.TemporaryDirectory() as empty, patch.object(four.sys, "platform", "linux"), \
                patch.object(four.os, "geteuid", return_value=65534, create=True), \
                patch.object(machines, "fleet", side_effect=AssertionError), \
                self.assertRaisesRegex(machines.Failure, "minimal Micro firmware"):
            four.run(self.images, self.elf, Path(empty).resolve())

    def test_rehashed_png_metadata_transparency_and_trailers(self):
        data = self.record()
        path = self.output / "restored.png"
        source = path.read_bytes()
        frame = four.desktop.decode(source)

        def save(**kwargs):
            buffer = BytesIO()
            frame.save(buffer, format="PNG", **kwargs)
            return buffer.getvalue()

        def replace(png):
            path.write_bytes(png)
            data["screens_sha256"][path.name] = machines.sha(png)
            self.file.write_bytes(four.encode(data))

        # Allow a different compressor and multiple IDAT chunks.
        # 可用其他压缩参数和多段 IDAT，禁止第二条压缩流。
        replace(save(compress_level=0))
        four.run(*self.paths, offline=True)
        meta = PngInfo()
        meta.add_text("note", "extra")
        extra = zlib.compress(b"payload")
        chunk = len(extra).to_bytes(4, "big") + b"IDAT" + extra
        chunk += zlib.crc32(chunk[4:]).to_bytes(4, "big")
        for bad in (save(transparency=(87, 225, 197)), save(pnginfo=meta),
                    source[:-12] + chunk + source[-12:], source + b"trailer",
                    source[:-4], source[:-1] + b"X"):
            replace(bad)
            self.reject()

    def test_no_receipt_if_linux_shutdown_fails_or_input_changes(self):
        for fault in (machines.Failure("abnormal exit"), lambda: self.elf.write_bytes(ELF + b"x")):
            with self.assertRaises(machines.Failure):
                self.record(fault)
            self.assertEqual(list(self.output.iterdir()), [])

    def test_reject_nonempty_and_overlapping_outputs_before_boot(self):
        (self.output / "keep").write_bytes(b"user")
        with patch.object(four.sys, "platform", "linux"), \
                patch.object(four.os, "geteuid", return_value=65534, create=True), \
                patch.object(machines, "fleet", side_effect=AssertionError):
            for folder in (self.output, self.images.parent, self.images):
                with self.assertRaises(machines.Failure):
                    four.run(self.images, self.elf, folder)
        self.assertEqual((self.output / "keep").read_bytes(), b"user")


if __name__ == "__main__":
    unittest.main()
