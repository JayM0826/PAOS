"""Synthetic snapshots only. / 仅使用合成快照。"""
import base64
import hashlib
from html.parser import HTMLParser
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from distribution.constellation import replay, test_four, test_run


def snapshot(status="NORMAL"):
    available = 20 if status == "NORMAL" else 19
    events = [
        ["desktop", "screen", "ready"], ["desktop", "key", "s"],
        ["desktop", "screen", "pending"], ["desktop", "key", "x"],
        ["desktop", "screen", "detached"], ["edge", "rx", f"SAMPLE 1 100 {available}"],
        ["micro", "rx", f"ACK 1 {status}"], ["desktop", "key", "r"],
        ["desktop", "screen", "restored"], ["desktop", "key", "q"],
        ["desktop", "shutdown", "guest-shutdown"],
    ]
    report = dict(transcript=events, resolution=[800, 600],
                  outcome=dict(desktop_pid=123, initial_panel_pid=124, restored_panel_pid=125,
                               total_kib=100, available_kib=available, pressure=status))
    pngs = {name + ".png": test_run.screen(name)
            for name in ("ready", "pending", "detached", "restored")}
    return report, dict(task=1, status=status, ack=f"ACK 1 {status}"), pngs


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.tags = []
        self.feed(text)
        self.close()

    def handle_starttag(self, name, attrs):
        self.tags.append((name, dict(attrs)))

    def find(self, tag):
        return [attrs for name, attrs in self.tags if name == tag]


class Replay(unittest.TestCase):
    def test_frames_and_receipts_follow_recording(self):
        for status, available in (("LOW", 19), ("NORMAL", 20)):
            data, receipt, pngs = snapshot(status)
            text = replay.render(data, receipt, pngs)
            page = Page(text)
            frames = page.find("img")
            self.assertEqual([frame["data-scene"] for frame in frames], list("0123"))
            self.assertEqual([base64.b64decode(frame["src"].split(",")[1], validate=True)
                              for frame in frames], list(pngs.values()))
            self.assertEqual([row["data-step"] for row in page.find("tr") if "data-step" in row],
                             list("01122223344"))
            self.assertIn(f"{available} / 100 KiB", text)
            self.assertIn(f"ACK 1 {status}", text)
            self.assertIn("guest-shutdown", text)
            self.assertIn("Micro 回执", text)
            self.assertIn("Micro receipt", text)
            for pid in ("123", "124", "125"):
                self.assertIn(f"<code>{pid}</code>", text)

    def test_data_is_never_markup_or_code(self):
        data, receipt, pngs = snapshot()
        attack = '</script><img src="//remote/" onerror="alert(1)"><script>'
        receipt["ack"] = data["outcome"]["pressure"] = data["resolution"][0] = attack
        data["transcript"].append([attack, "shutdown", attack])
        text = replay.render(data, receipt, pngs)
        page = Page(text)
        self.assertNotIn(attack, text)
        self.assertIn("&lt;/script&gt;", text)
        self.assertEqual(page.find("script"), [{}])
        self.assertEqual(len(page.find("img")), 4)
        for tag, attrs in page.tags:
            self.assertFalse(any(key.startswith("on") or key == "href" for key in attrs))
            if "src" in attrs:
                self.assertEqual(tag, "img")
                self.assertTrue(attrs["src"].startswith("data:image/png;base64,"))
        policy, = [m["content"] for m in page.find("meta")
                   if m.get("http-equiv") == "Content-Security-Policy"]
        self.assertIn("default-src 'none'", policy)
        self.assertIn("img-src data:", policy)
        self.assertNotIn("unsafe-inline", policy)
        for tag in ("style", "script"):
            content = text.split(f"<{tag}>")[1].split(f"</{tag}>")[0].encode("utf-8")
            digest = base64.b64encode(hashlib.sha256(content).digest()).decode("ascii")
            self.assertIn(f"{tag}-src 'sha256-{digest}'", policy)

    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        base = Path(root.name).resolve()
        self.inputs = (base / "images", base / "indicator.elf", base / "evidence")
        self.output = base / "view.html"

    def test_verified_snapshot_only_and_exclusive_create(self):
        verified = snapshot()
        with patch.object(replay.four, "run", return_value=verified) as check:
            replay.write(*self.inputs, self.output)
            check.assert_called_once_with(*self.inputs, offline=True)
            self.assertEqual(self.output.read_bytes(), replay.render(*verified).encode("utf-8"))
            self.output.write_bytes(b"previous")
            with self.assertRaises(FileExistsError):
                replay.write(*self.inputs, self.output)
            self.assertEqual(self.output.read_bytes(), b"previous")

    def test_invalid_evidence_and_render_error_leave_no_output(self):
        with patch.object(replay.four, "run", side_effect=ValueError):
            with self.assertRaises(ValueError):
                replay.write(*self.inputs, self.output)
        self.assertFalse(self.output.exists())
        with patch.object(replay.four, "run", return_value=({}, {}, {})):
            with self.assertRaises(KeyError):
                replay.write(*self.inputs, self.output)
        self.assertFalse(self.output.exists())

    def test_unsafe_destinations_blocked_before_verification(self):
        with patch.object(replay.four, "run") as check:
            for out in (Path("local.html"), self.inputs[0] / "file.html", self.inputs[2] / "file.html",
                        self.output.with_suffix(".png"), self.output.with_name("view:stream.html"),
                        self.output.parent / ".." / "outside.html"):
                with self.subTest(out=out), self.assertRaises(replay.machines.Failure):
                    replay.write(*self.inputs, out)
            check.assert_not_called()

    def test_cli_rechecks_synthetic_archive_and_rejects_tampering(self):
        fixture = test_four.Evidence()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        fixture.record()
        command = [sys.executable, "-B", "-m", "distribution.constellation.replay", *fixture.paths]
        result = subprocess.run([*command, self.output], capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"ACK 1 NORMAL", self.output.read_bytes())
        fixture.receipt.write_bytes(b'{"ack":"untrusted-value"}')
        second = self.output.with_name("second.html")
        result = subprocess.run([*command, second], capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"FAIL offline replay", result.stderr)
        self.assertNotIn(b"untrusted-value", result.stderr)
        self.assertFalse(second.exists())


if __name__ == "__main__":
    unittest.main()
