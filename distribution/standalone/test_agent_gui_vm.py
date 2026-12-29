"""Exercise two panel sessions with one live in-memory service.
内存中同一服务连续打开两次任务面板。
"""
from collections import deque
import time
import unittest
from unittest.mock import Mock, patch

from PIL import Image

from distribution.unified import agent_cli, domain_service
from . import agent_gui_vm as gui


class Reopen(unittest.TestCase):
    def setUp(self):
        self.vm = Mock()
        self.vm.process.poll.return_value = None
        self.core = Mock(healthy=True)
        self.core.execute.side_effect = lambda n, cap, callback: callback()
        store = Mock()
        store.load.return_value = {}
        self.service = domain_service.Domain(store, self.core)
        self.addCleanup(self.service.close)
        self.sessions = 0
        self.fault = None
        self.frames = deque()
        self.vm.shot.side_effect = lambda name: self.frames.popleft()
        self.enterContext(patch.object(gui.agent_vm, "_request", side_effect=self.request))
        self.enterContext(patch.object(gui.agent_vm, "_line", return_value=b"PAOS EXIT agent 0"))
        self.enterContext(patch.object(domain_service.domain_peer, "invoke",
                                       side_effect=lambda actor, req, dispatch: dispatch(actor, req)))
        self.enterContext(patch.object(gui.agent_desktop.select, "select", return_value=([1], [], [])))
        self.enterContext(patch.object(gui.time, "sleep"))

    def request(self, process, deadline, text, *, interact=None):
        if text == "quit":
            return dict(ok=True, data={"quit": True})
        if text == "desktop":
            self.sessions += 1
            keys = Mock()
            keys.read.side_effect = (["g", "r", "down", "g", "x", "esc"]
                                     if self.sessions == 1 else ["down", "esc"])

            def paint(tasks, index, message):
                pixels = gui.agent_desktop._pixels(800, tasks, index, message)
                self.frames.append(Image.frombytes("RGB", (800, 600), bytes(pixels), "raw", "BGRX"))

            gui.agent_desktop._session(self.service.user, keys, paint)
            interact()
            self.assertFalse(self.frames)
            if self.sessions == 2 and self.fault == "core":
                self.core.healthy = False
            return dict(ok=True, data=True)
        reply = self.service.user(agent_cli.parse(text))
        if self.sessions == 2 and self.fault == "receipt" and text == "task receipt 1":
            reply["data"]["result"] += 1
        return reply

    def exercise(self):
        return gui._exercise(self.vm, time.monotonic()+30)

    def test_same_service(self):
        result = self.exercise()
        self.assertEqual(result["commands"].count("desktop"), 2)
        self.assertEqual(result["commands"].count("system status"), 2)
        self.assertEqual(result["keys"], ["g", "r", "down", "g", "x", "esc", "down", "esc"])
        self.assertEqual(len(result["frames"]), 8)
        self.assertTrue(result["panel_reopened"] and result["core_ready_after_reopen"])
        self.assertEqual(result["tasks"], self.service.state["tasks"])
        self.core.execute.assert_called_once()

    def test_transient_blank_from_pc_capture(self):
        capture = self.vm.shot.side_effect
        def delayed(label):
            self.vm.shot.side_effect = capture
            raise RuntimeError("blank framebuffer")
        self.vm.shot.side_effect = delayed
        self.exercise()

    def test_other_capture_errors_are_fatal(self):
        self.vm.shot.side_effect = RuntimeError("capture failed")
        with self.assertRaisesRegex(RuntimeError, "capture failed"):
            self.exercise()
        self.assertEqual(self.vm.shot.call_count, 1)

    def test_dead_core(self):
        self.fault = "core"
        with self.assertRaisesRegex(gui.Failure, "unexpected reply"):
            self.exercise()

    def test_changed_receipt(self):
        self.fault = "receipt"
        with self.assertRaisesRegex(gui.Failure, "unexpected reply"):
            self.exercise()
