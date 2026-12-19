"""Offline cancellation archive replay / 离线回放取消记录。"""
import json
import unittest

import console_driver as driver
import test_console


class CancelArchiveTest(unittest.TestCase):
    def test_truncated_cancel_reply(self):
        fixture = test_console.ConsoleTest()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        prefix = b"PAOS_REPLY cancel "
        for arch in ("x86_64", "aarch64"):
            for phase, _ in driver.SESSIONS:
                with self.subTest(arch=arch, phase=phase):
                    fixture.prepare(arch)
                    driver.verify_console(arch, fixture.root)

                    path = fixture.root / (phase + ".log")
                    archive = path.read_bytes()
                    reply, = (line for line in archive.splitlines() if line.startswith(prefix))
                    self.assertTrue(reply.endswith(b"}"))
                    truncated = reply[:-1]
                    path.write_bytes(archive.replace(reply, truncated, 1))
                    with self.assertRaises(json.JSONDecodeError) as error:
                        driver.verify_console(arch, fixture.root)
                    self.assertEqual(error.exception.doc, truncated[len(prefix):].decode("utf-8"))
