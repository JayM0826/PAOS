"""Offline host runner checks. / 离线验证宿主并行测试工具。"""

import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest.mock import Mock, patch

from distribution.local import verify


class Limits(unittest.TestCase):
    def test_every_limit_caps_parallelism(self):
        for requested, suites, cpus, memory, expected in [
            (10, 5, 16, 16384, 5),
            (2, 5, 16, 16384, 2),
            (8, 5, 3, 16384, 3),
            (8, 5, 8, 1536, 2),
            (8, 5, 8, 1535, 1),
            (8, 5, 8, 0, 1),
            (8, 5, 8, None, 1),
        ]:
            with self.subTest(requested=requested, cpus=cpus, memory=memory):
                self.assertEqual(verify.job_count(requested, range(suites), cpus, memory), expected)

    def test_memavailable_and_nested_cgroup_v2(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        proc = root / "proc"
        mount = root / "cgroup"
        (proc / "self").mkdir(parents=True)
        leaf = mount / "parent/child"
        leaf.mkdir(parents=True)
        (proc / "meminfo").write_text("MemTotal: 9999999 kB\nMemAvailable:   4194304 kB\n")
        self.assertEqual(verify.linux_limits(8, proc, mount), (8, 4096))
        (proc / "self/cgroup").write_text("0::/parent/child\n")
        (mount / "cpu.max").write_text("max 100000\n")
        (leaf.parent / "cpu.max").write_text("250000 100000\n")
        (leaf / "cpu.max").write_text("300000 100000\n")
        (leaf.parent / "memory.max").write_text(str(2048 * verify.MIB))
        (leaf.parent / "memory.current").write_text(str(128 * verify.MIB))
        (leaf / "memory.max").write_text("max\n")
        self.assertEqual(verify.linux_limits(8, proc, mount), (2, 1920))
        (leaf / "cpu.max").write_text("50000 100000\n")
        (leaf / "memory.max").write_text(str(1024 * verify.MIB))
        (leaf / "memory.current").write_text(str(1100 * verify.MIB))
        self.assertEqual(verify.linux_limits(8, proc, mount), (1, 0))

    def test_no_memory_estimate_when_proc_is_missing(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.assertEqual(verify.linux_limits(2, root, root), (2, None))


PASS = """
import unittest
class Example(unittest.TestCase):
    def test_ok(self):
        pass
"""


class Interruptions(unittest.TestCase):
    def test_late_completion_cannot_pass(self):
        child = Mock(returncode=0)
        child.poll.return_value = 0
        with (patch.object(verify, "launch", return_value=child),
              patch.object(verify.time, "monotonic", side_effect=[0, 1.015]),
              patch.object(verify, "stop") as stop, contextlib.redirect_stderr(io.StringIO())):
            folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
            rows = verify.run(["pc"], 1, 1, False, folder)
        stop.assert_called_once_with(child)
        self.assertEqual(rows[0]["status"], "timeout")

    def test_signal_during_launch_reaps_child_and_stops_dispatch(self):
        child = Mock()

        def cancel(name, folder):
            verify.request_stop(15, None)
            return child

        with (patch.object(verify, "cancelled", 0),
              patch.object(verify, "launch", side_effect=cancel) as launch,
              patch.object(verify, "stop") as stop, self.assertRaises(SystemExit) as raised):
            verify.run(["pc", "mesh"], 2, 1, False, Path("."))
        self.assertEqual(raised.exception.code, 143)
        launch.assert_called_once()
        stop.assert_called_once_with(child)

    def test_cleanup_failure_preserves_summary_and_fails(self):
        output = io.StringIO()
        with (patch.object(tempfile, "TemporaryDirectory") as temp,
              patch.object(verify, "run", return_value=[dict(name="pc", status="passed", tests=1)]),
              contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO())):
            temp.return_value.__enter__.return_value = "."
            temp.return_value.__exit__.side_effect = PermissionError("locked file")
            self.assertEqual(verify.main(["--suite", "pc", "--json"]), 1)
        report = json.loads(output.getvalue())
        self.assertEqual(report["tests"], 1)
        self.assertIn("locked file", report["error"])

    def test_last_worker_cancellation_cannot_report_success(self):
        child = Mock(returncode=0)
        child.poll.side_effect = lambda: verify.request_stop(15, None) or 0
        with (patch.object(verify, "cancelled", 0),
              patch.object(verify, "launch", return_value=child),
              patch.object(verify, "outcome", return_value=dict(status="passed", tests=1)),
              self.assertRaises(SystemExit) as raised):
            verify.main(["--suite", "pc"])
        self.assertEqual(raised.exception.code, 143)


class Cli(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve() / "test repo"
        self.tmp = self.root / "temp"
        self.tmp.mkdir(parents=True)
        self.dist = self.root / "distribution"
        self.local = self.dist / "local"
        self.local.mkdir(parents=True)
        for name in ("verify.py", "worker.py"):
            shutil.copyfile(Path(__file__).with_name(name), self.local / name)

    def suite(self, name, text=PASS):
        folder = self.dist / name
        folder.mkdir()
        (folder / "test_example.py").write_text(textwrap.dedent(text), encoding="utf-8")

    def invoke(self, *args, code=0):
        env = dict(os.environ, TMPDIR=str(self.tmp), TMP=str(self.tmp), TEMP=str(self.tmp))
        result = subprocess.run(
            [sys.executable, "-B", self.local / "verify.py", "--json", *args],
            env=env, cwd=self.tmp, capture_output=True, timeout=30,
        )
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertEqual(list(self.tmp.iterdir()), [])
        if code != 2:
            return json.loads(result.stdout), result.stderr

    def test_defaults_add_mesh_only_when_present(self):
        for name in verify.DEFAULTS:
            self.suite(name)
        report, _ = self.invoke("-j", "1")
        self.assertEqual(report["jobs"], 1)
        self.assertEqual([row["name"] for row in report["suites"]], list(verify.DEFAULTS))
        self.assertEqual(report["tests"], 4)
        self.suite("mesh")
        report, _ = self.invoke()
        self.assertEqual(report["tests"], 5)
        self.assertEqual(report["suites"][-1]["name"], "mesh")

    def test_parallel_workers_use_different_private_temp_dirs(self):
        # Rendezvous detects serial execution without a wall-clock speed assertion.
        # 两个进程互相等待就绪信号，避免用耗时判断并发。
        fixture = """
        import os, tempfile, time, unittest
        from pathlib import Path
        class Example(unittest.TestCase):
            def test_isolation(self):
                folder = Path(tempfile.gettempdir())
                self.assertEqual({os.environ[k] for k in ('TEMP', 'TMPDIR', 'TMP')}, {str(folder)})
                Path(folder.name + '.ready').write_text(str(folder), encoding='utf-8')
                deadline = time.monotonic() + 10
                while len(list(Path('.').glob('*.ready'))) < 2:
                    self.assertLess(time.monotonic(), deadline)
                    time.sleep(.02)
        """
        self.suite("pc", fixture)
        self.suite("forge", fixture)
        with patch.object(verify, "ROOT", self.root):
            rows = verify.run(["pc", "forge"], 2, 15, False, self.tmp)
        self.assertEqual([row["status"] for row in rows], ["passed", "passed"])
        for name in ("pc", "forge"):
            path = (self.root / f"{name}.ready").read_text(encoding="utf-8")
            self.assertEqual(Path(path), self.tmp / name)

    def test_assertion_import_error_and_missing_suite_do_not_hide_success(self):
        self.suite("pc", PASS.replace("pass", "self.fail('visible failure')"))
        self.suite("forge", "raise ImportError('missing dependency')")
        self.suite("indicator")
        report, log = self.invoke("--suite", "pc", "--suite", "forge", "--suite", "mesh",
                                  "--suite", "indicator", code=1)
        self.assertEqual(report["failed_suites"], 3)
        self.assertEqual([r["status"] for r in report["suites"]], ["failed", "failed", "error", "passed"])
        self.assertIn(b"visible failure", log)
        self.assertIn(b"missing dependency", log)

    def test_empty_and_early_zero_exit_are_not_success(self):
        self.suite("pc", "")
        self.suite("mesh", "import os\nos._exit(0)")
        report, _ = self.invoke("--suite", "pc", "--suite", "mesh", code=1)
        self.assertEqual([r["status"] for r in report["suites"]], ["empty", "error"])

    def test_partial_and_complete_skips(self):
        skipped = PASS.replace("pass", "self.skipTest('example')")
        self.suite("mesh", skipped)
        self.suite("pc", PASS + skipped.replace("Example", "Other"))
        report, _ = self.invoke("--suite", "pc")
        self.assertEqual((report["tests"], report["skipped"]), (2, 1))
        for args in (("--suite", "mesh"), ("--suite", "pc", "--fail-on-skip")):
            report, _ = self.invoke(*args, code=1)
            self.assertEqual(report["suites"][0]["status"], "skipped")

    def test_timeout_allows_queued_suite_to_run(self):
        self.suite("pc", "import time\ntime.sleep(60)")
        self.suite("forge")
        report, _ = self.invoke("-j", "1", "--timeout", "2", "--suite", "pc",
                                "--suite", "forge", code=1)
        self.assertEqual([r["status"] for r in report["suites"]], ["timeout", "passed"])

    def test_more_skips_than_methods_when_some_subtests_still_run(self):
        self.suite("mesh", """
        import unittest
        class Example(unittest.TestCase):
            def test_subcases(self):
                for i in range(3):
                    with self.subTest(i=i):
                        if i:
                            self.skipTest('example')
        """)
        report, _ = self.invoke("--suite", "mesh")
        self.assertEqual((report["tests"], report["skipped"]), (1, 2))

    def test_invalid_arguments(self):
        for args in (("--suite", "../pc"), ("--suite", "mesh", "--suite", "mesh"),
                     ("--jobs", "0"), ("--timeout", "-1"), ("--timeout", "3601")):
            with self.subTest(args=args):
                self.invoke(*args, code=2)


if __name__ == "__main__":
    unittest.main()
