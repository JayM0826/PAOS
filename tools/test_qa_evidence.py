"""Failure semantics for the QA launchers. / 验证检查入口的失败语义。"""
import json
import os
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.qa_counts import summary
from tools.qa_finish import finish


class Counts(unittest.TestCase):
    def test_omissions_are_not_passes(self):
        output = "test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;"
        self.assertEqual(summary(output, "full", 0)["verdict"], "PASS")
        self.assertEqual(summary(output, "portable", 0)["verdict"], "PARTIAL")
        self.assertEqual(summary(output.replace("0 ignored", "1 ignored"), "full", 0)["verdict"],
                         "PARTIAL")
        self.assertEqual(summary(output, "full", 124)["exit"], 124)
        self.assertEqual(summary("", "full", 0)["verdict"], "FAIL")
        self.assertEqual(summary(output.replace("0 filtered", "1 filtered"), "full", 0)["verdict"],
                         "PARTIAL")
        self.assertTrue(summary(output.split("0 measured")[0], "full", 0)["incomplete"])


@unittest.skipUnless(sys.platform == "linux", "Linux subprocess controls")
class ProcessLimits(unittest.TestCase):
    def test_orphaned_inner_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp).resolve() / "child"
            result = subprocess.run(
                [sys.executable, "-I", "-B", "tools/qa_supervise.py", "1", "bash", "-c",
                 'timeout --foreground 20s bash -c \'echo $$ > "$1"; exec sleep 15\' child "$1" & wait',
                 "parent", str(marker)], timeout=8)
            self.assertEqual(result.returncode, 124)
            self.assertFalse(Path("/proc", marker.read_text().strip()).exists())

    def test_stage_timeouts_share_the_group(self):
        wrapper = Path("tools/qa_cloud.sh").read_text(encoding="utf-8")
        stages = [line for line in wrapper.split("<<'QA'", 1)[1].splitlines()
                  if line.startswith("timeout ")]
        self.assertGreaterEqual(len(stages), 5)
        for stage in stages:
            self.assertTrue(stage.startswith("timeout --foreground "), stage)

    def test_ip_sockets_blocked_in_child(self):
        subprocess.run([sys.executable, "-I", "-B", "tools/qa_offline.py", sys.executable,
                        "-I", "-B", "-c",
                        "import socket, unittest; unittest.TestCase().assertRaises("
                        "PermissionError, socket.socket, socket.AF_INET)"], check=True, timeout=8)


@unittest.skipUnless(hasattr(os, "O_DIRECTORY"), "requires Linux directory sync")
class Finalization(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        job = self.job = Path(temp.name)
        (job / "pair/launch-01").mkdir(parents=True)
        self.args = (job, "a"*40, "b"*64, "smoke")
        for key, value in zip(("commit", "pin", "mode"), self.args[1:]):
            (job / key).write_text(value+"\n")
        common = dict(boots=1, completed=2, allowed=False)
        state = dict(**common, build=self.args[2])
        row = dict(**state, mode="smoke", tasks=2, reports=2, offsets_ms=[0, 10], span_ms=10)
        (job / "pair/checkpoint.json").write_text(json.dumps(state))
        (job / "pair/launch-01/evidence.json").write_text(json.dumps(row))
        (job / "results.jsonl").write_text(json.dumps(row)+"\n")

    def test_publish_and_refuse_duplicate(self):
        finish(*self.args)
        self.assertEqual((self.job / "PASS").read_text(), " ".join(self.args[1:])+"\n")
        self.assertRaises(ValueError, finish, *self.args)

    def test_consistent_output_from_wrong_build(self):
        for path in ("results.jsonl", "pair/launch-01/evidence.json"):
            row = json.loads((self.job / path).read_bytes())
            (self.job / path).write_text(json.dumps(dict(row, build="c"*64)))
        self.assertRaises(ValueError, finish, *self.args)
        self.assertFalse((self.job / "PASS").exists())

    def test_broken_output_and_interrupted_publish(self):
        for target in ("builtins.print", "os.replace", "os.open"):
            with patch(target, side_effect=OSError):
                self.assertRaises(OSError, finish, *self.args)
            self.assertFalse((self.job / "PASS").exists())
            (self.job / ".pass.tmp").unlink(missing_ok=True)

    def test_sync_failure_cannot_pass(self):
        with patch("os.fsync", side_effect=[None, OSError()]):
            self.assertRaises(OSError, finish, *self.args)
        self.assertFalse((self.job / "PASS").exists())

    def test_pending_or_disagreement(self):
        flag = self.job / "pair/pending"
        flag.touch()
        self.assertRaises(ValueError, finish, *self.args)
        flag.unlink()
        (self.job / "results.jsonl").write_text("{}")
        self.assertRaises(ValueError, finish, *self.args)
        self.assertFalse((self.job / "PASS").exists())
