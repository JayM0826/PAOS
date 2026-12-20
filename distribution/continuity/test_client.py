"""Private Core stream cancellation. / 验证私有核心命令流中断处理。"""
import os
from pathlib import Path
import select
import signal
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from .client import Client, Session


@unittest.skipUnless(os.environ.get("PAOS_CORE_CLI"), "requires PAOS_CORE_CLI")
class ClientTests(unittest.TestCase):
    def setUp(self):
        self.cli = Path(os.environ["PAOS_CORE_CLI"])
        self.db = Path(self.enterContext(TemporaryDirectory())).resolve() / "core.db"

    def test_cancelled_or_failed_read_invalidates_stream_before_reuse(self):
        wait = select.select
        for error, expected in [(KeyboardInterrupt, KeyboardInterrupt), (OSError, RuntimeError)]:
            with self.subTest(error=error):
                db = self.db.with_name(error.__name__ + ".db")

                def stop_before_read(*args):
                    # Delay cancellation until the actual CLI response is in the pipe.
                    # 等真实命令行的回复进入管道再模拟中断。
                    self.assertTrue(wait(*args)[0])
                    raise error

                with self.assertRaisesRegex(RuntimeError, "session unusable"):
                    with Client(self.cli, db, "lab", "system-init") as api:
                        with patch.object(select, "select", stop_before_read), self.assertRaises(expected):
                            api.call("status")
                        self.assertEqual(api.proc.wait(timeout=5), -signal.SIGKILL)
                        with patch.object(Session, "request", side_effect=AssertionError("reused stream")):
                            api.call("store_info")
                self.assertTrue(api.proc.stdin.closed and api.proc.stdout.closed)
                with Client(self.cli, db, "lab", "system-read") as fresh:
                    self.assertEqual(fresh.call("store_info"), {"version": 2, "archived": False})

    def test_confirmed_policy_denial_keeps_session_usable(self):
        with Client(self.cli, self.db, "lab", "system-init") as api:
            self.assertEqual(api.reject("claim", id="missing"), "denied")
            self.assertEqual(api.call("status")["tasks"], 0)