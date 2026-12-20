"""Host-only frame, input and process tests. / 离屏、输入与进程测试。"""
from collections import deque
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import os
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import panel


STATE = dict(page=1, device="ab043932406afe39", boots=8, generation=2, completed=12,
             latest="desktop", edge=True, remaining=490, credit=8100, allowed=False,
             blocked=False, approval=False, route="online-fixture", worker=388, status="ready")


class Artwork(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.enterClassContext(patch.object(panel, "ROOT", Path(temp.name)))
        cls.addClassCleanup(panel._read.cache_clear)
        panel.build(panel.ROOT)

    def test_pages(self):
        for width in panel.SIZES:
            frames = set()
            for page in range(9):
                data = panel.pixels(dict(STATE, page=page or 1, approval=not page), width)
                self.assertEqual(len(data), 3 * width * width)
                frames.add(sha256(data).digest())
            self.assertEqual(len(frames), 9)

    def test_live_values(self):
        for page, field, value in [(1, "latest", "edge"), (2, "device", "f"*16),
                                   (3, "edge", False), (4, "worker", 44),
                                   (5, "allowed", True), (6, "credit", 8050),
                                   (7, "completed", 13), (8, "generation", 3),
                                   (1, "status", "denied"), (0, "remaining", 0)]:
            state = dict(STATE, page=page or 1, approval=not page)
            with self.subTest(page=page, field=field):
                self.assertTrue(panel.pixels(state, 800) !=
                                panel.pixels({**state, field: value}, 800))

    def test_reject_non_public_data(self):
        for change in (dict(api_key="never"), dict(device="x"*16), dict(allowed=1),
                       dict(page=True), dict(credit=-1), dict(boots=10**16),
                       dict(route="other"), dict(latest="untrusted"), dict(status="arbitrary")):
            with self.assertRaises(ValueError):
                panel.pixels({**STATE, **change}, 800)

    def test_damaged_asset_fails(self):
        panel._read.cache_clear()
        asset = panel.ROOT / "page1-800.bgra.z"
        data = asset.read_bytes()
        try:
            asset.write_bytes(data + b"junk")
            with self.assertRaises(ValueError):
                panel.pixels(STATE, 800)
        finally:
            asset.write_bytes(data)


class Process(unittest.TestCase):
    def test_private_pipe_restart_and_refusal(self):
        popen = subprocess.Popen
        def start(cmd, **kwargs):
            self.assertTrue(kwargs["close_fds"])
            self.assertNotIn(STATE["device"], str(cmd))
            script = ("import json, sys\nfor line in sys.stdin:\n"
                      "    assert json.loads(line) == " + repr(STATE) + "\n"
                      "    print('+', end='', flush=True)")
            return popen([sys.executable, "-B", "-c", script], **kwargs)

        with patch.object(subprocess, "Popen", side_effect=start), closing(panel.Panel()) as viewer:
            self.assertTrue(viewer.alive)
            child = viewer.process
            with self.assertRaises(ValueError):
                viewer.render(dict(STATE, identity="not public"))
            viewer.render(STATE)
            viewer.restart()
            self.assertEqual(child.returncode, 0)
            self.assertTrue(viewer.alive)
            viewer.render(STATE)
            viewer.process.kill()
            viewer.process.wait()
            self.assertFalse(viewer.alive)
            with self.assertRaises(OSError):
                viewer.render(STATE)
            viewer.restart()
            viewer.render(STATE)
        self.assertFalse(viewer.alive)


class Controls(unittest.TestCase):
    def setUp(self):
        self.events = deque()
        kb = panel.kb
        self.fd, writer = os.pipe()
        os.close(writer)
        self.enterContext(patch.object(kb, "_open_keyboard", return_value=self.fd))
        io = self.enterContext(patch.object(kb, "os"))
        io.read.side_effect = self.read
        self.enterContext(patch.object(kb, "_get", return_value=bytes(96)))
        self.enterContext(patch.object(kb, "_now", side_effect=lambda: self.us))
        self.enterContext(patch.object(kb.select, "select",
                                       side_effect=lambda *args: ([self.fd] if self.events else [], [], [])))
        self.us = 10_000_000
        self.keys = panel.Keyboard()
        self.addCleanup(self.keys.close)

    def queue(self, code, stale=False):
        self.us += 1000
        sec, us = divmod(self.us, 1_000_000)
        for event in [(1, code, 1), (0, 0, 0), (1, code, 0), (0, 0, 0)]:
            self.events.append(panel.kb._EVENT.pack(sec - int(stale), us, *event))

    def read(self, fd, n):
        if not self.events:
            raise BlockingIOError
        return self.events.popleft()

    def test_heartbeat_does_not_consume_arm(self):
        for code, key in [(28, "enter"), (2, "1"), (9, "8"), (30, "a"), (19, "r"),
                          (17, "w"), (25, "p"), (20, "t"), (16, "q"), (21, "invalid")]:
            self.keys.arm()
            self.assertIsNone(self.keys.read(timeout=2))
            self.queue(code)
            self.assertEqual(self.keys.read(timeout=2), key)
            with self.assertRaises(PermissionError):
                self.keys.read()

    def test_confirmation_requires_fresh_single_stroke(self):
        self.queue(21)
        self.keys.arm()
        self.assertEqual(self.keys.read(approval=True), "n")
        self.keys.arm()
        self.queue(21, stale=True)
        with self.assertRaises(PermissionError):
            self.keys.read(approval=True)
        self.keys.arm()
        self.queue(21)
        self.queue(21)
        self.assertEqual(self.keys.read(approval=True), "n")
        self.keys.arm()
        self.queue(21)
        self.assertEqual(self.keys.read(approval=True), "y")
        self.keys.arm()
        self.queue(28)
        self.assertEqual(self.keys.read(approval=True), "n")
