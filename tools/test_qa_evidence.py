"""Failure semantics for the QA launchers. / 验证检查入口的失败语义。"""
from hashlib import file_digest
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


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux account")
class Finalization(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pins = {}
        for role in ("desktop", "edge"):
            with tempfile.TemporaryFile() as image:
                image.write(role.encode("ascii"))
                image.truncate(32 << 20)
                image.seek(0)
                cls.pins[role] = file_digest(image, "sha256").hexdigest()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.job = Path(temp.name).resolve()
        self.pair = self.job / "pair"
        self.pair.mkdir(mode=0o700)
        (self.pair / "launch-01").mkdir(mode=0o700)
        (self.pair / "volumes").mkdir(mode=0o700)
        (self.pair / "lock").touch(mode=0o600)
        for role in self.pins:
            with (self.pair / "volumes" / (role + ".img")).open("xb") as image:
                os.fchmod(image.fileno(), 0o600)
                image.write(role.encode("ascii"))
                image.truncate(32 << 20)
        self.records("smoke")

    def records(self, mode):
        job = self.job
        self.args = (job, "a"*40, "b"*64, mode)
        for key, value in zip(("commit", "pin", "mode"), self.args[1:]):
            (job / key).write_text(value+"\n")
        stamps = [600000 * i for i in range(49)] if mode == "endurance" else [0, 10]
        count = len(stamps)
        common = dict(boots=1, completed=count, allowed=mode != "smoke", build=self.args[2])
        state = dict(**common, pins=self.pins, devices=dict(desktop="1"*16, edge="2"*16))
        row = dict(**common, mode=mode, tasks=count, reports=count, offsets_ms=stamps, span_ms=stamps[-1])
        checkpoint = self.pair / "checkpoint.json"
        checkpoint.write_text(json.dumps(state, sort_keys=True)+"\n")
        checkpoint.chmod(0o600)
        (self.pair / "launch-01/evidence.json").write_text(json.dumps(row, sort_keys=True)+"\n")
        rows = [] if mode != "endurance" else [
            dict(task=i, offset_ms=s) for i, s in enumerate(stamps, 1)]
        (job / "results.jsonl").write_text("".join(json.dumps(item)+"\n" for item in [*rows, row]))

    def test_publish_and_refuse_duplicate(self):
        finish(*self.args)
        self.assertEqual((self.job / "PASS").read_text(), " ".join(self.args[1:])+"\n")
        self.assertRaises(ValueError, finish, *self.args)

    def test_isolated_cli_smoke(self):
        self.run_cli()

    def test_isolated_cli_reconnect(self):
        self.records("reconnect")
        self.run_cli()

    def test_isolated_cli_endurance(self):
        self.records("endurance")
        self.run_cli()

    def run_cli(self):
        script = Path(__file__).resolve().with_name("qa_finish.py")
        proc = subprocess.run([sys.executable, "-I", "-B", script, *self.args],
                              cwd=self.job, capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["mode"], self.args[-1])
        self.assertEqual((self.job / "PASS").read_text(), " ".join(self.args[1:])+"\n")

    def test_missing_image_reports_no_private_inputs(self):
        (self.pair / "volumes/edge.img").unlink()
        script = Path(__file__).resolve().with_name("qa_finish.py")
        proc = subprocess.run([sys.executable, "-I", "-B", script, *self.args],
                              cwd=self.job, capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(proc.stdout, "")
        self.assertNotIn(str(self.job), proc.stderr)
        self.assertNotIn(self.args[2], proc.stderr)
        self.assertFalse((self.job / "PASS").exists())

    def test_swapped_checkpoint_pins(self):
        checkpoint = self.pair / "checkpoint.json"
        state = json.loads(checkpoint.read_bytes())
        pins = state["pins"]
        pins["desktop"], pins["edge"] = pins["edge"], pins["desktop"]
        checkpoint.write_text(json.dumps(state, sort_keys=True)+"\n")
        self.assertRaises(ValueError, finish, *self.args)
        self.assertFalse((self.job / "PASS").exists())

    def test_next_even_dangling_or_valid_blocks_publication(self):
        target = self.pair / "next"
        target.symlink_to(self.job / "absent")
        self.assertRaises(ValueError, finish, *self.args)
        target.unlink()
        target.write_bytes((self.pair / "checkpoint.json").read_bytes())
        target.chmod(0o600)
        self.assertRaises(ValueError, finish, *self.args)
        self.assertTrue(target.exists())
        self.assertFalse((self.job / "PASS").exists())

    def test_either_volume_changed(self):
        for role in self.pins:
            with self.subTest(role=role):
                with (self.pair / "volumes" / (role + ".img")).open("r+b") as image:
                    image.write(b"X")
                    image.flush()
                    self.assertRaises(ValueError, finish, *self.args)
                    self.assertFalse((self.job / "PASS").exists())
                    image.seek(0)
                    image.write(role.encode("ascii"))

    def test_writer_conflict(self):
        import fcntl
        with (self.pair / "lock").open("rb") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.assertRaises(BlockingIOError, finish, *self.args)
        self.assertFalse((self.job / "PASS").exists())

    def test_recheck_failure_never_publishes(self):
        def mutate(*args, **kwargs):
            with (self.pair / "volumes/edge.img").open("r+b") as image:
                image.write(b"X")

        with patch("builtins.print", side_effect=mutate), patch("os.replace") as publish:
            self.assertRaises(ValueError, finish, *self.args)
            publish.assert_not_called()
        self.assertFalse((self.job / "PASS").exists())

    def test_excludes_writers_until_publication(self):
        import fcntl
        replace = os.replace

        def check(source, target):
            for name in ("lock", "volumes"):
                fd = os.open(self.pair / name, os.O_RDONLY)
                try:
                    with self.assertRaises(BlockingIOError):
                        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                finally:
                    os.close(fd)
            replace(source, target)

        with patch("os.replace", side_effect=check):
            finish(*self.args)
        self.assertTrue((self.job / "PASS").is_file())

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
