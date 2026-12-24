"""Takeover boundaries on both hosts. / 双平台接管边界。"""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from tools import takeover as entry

ci = entry.takeover_ci
env = entry.setup
SHA = "a" * 40


class Remote(unittest.TestCase):
    def setUp(self):
        self.ref = dict(ref="refs/heads/main", object=dict(sha=SHA))
        self.run = dict(id=7, run_attempt=2, head_sha=SHA, head_branch="main", event="push",
                        status="completed", conclusion="success", path=".github/workflows/ci.yml")
        self.jobs = [dict(name=name, status="completed", head_sha=SHA, conclusion="success",
                          run_id=7, run_attempt=2) for name in ci.REQUIRED]
        self.calls = []

    def get(self, path):
        self.calls.append(path)
        if path == "/git/ref/heads/main":
            return self.ref
        if path == f"/actions/runs/7/attempts/{self.run['run_attempt']}/jobs?per_page=100":
            return dict(total_count=len(self.jobs), jobs=self.jobs)
        self.assertEqual(path, "/actions/workflows/ci.yml/runs?branch=main&event=push&per_page=1")
        return dict(workflow_runs=[self.run])

    def test_two_ref_and_attempt_reads(self):
        self.assertEqual(ci.verify(SHA, self.get), 7)
        self.assertEqual(len(self.calls), 5)

    def test_wrong_commit_or_attempt(self):
        for field, value in (("event", "pull_request"), ("head_branch", "fork"),
                             ("head_sha", "b"*40), ("run_attempt", 3), ("conclusion", "failure")):
            with patch.dict(self.run, {field: value}), self.assertRaises(ValueError):
                ci.verify(SHA, self.get)

    def test_missing_skipped_or_pending(self):
        for state in ("skipped", None):
            with patch.dict(self.jobs[0], conclusion=state), self.assertRaises(ValueError):
                ci.verify(SHA, self.get)
        self.jobs.pop()
        with self.assertRaises(ValueError):
            ci.verify(SHA, self.get)

    def test_moving_ref_or_rerun(self):
        def change(path):
            if len(self.calls) == 3:
                self.run["id"] = 8
            return self.get(path)
        with self.assertRaises(ValueError):
            ci.verify(SHA, change)
        self.calls.clear()
        self.run["id"] = 7

        def moved(path):
            if len(self.calls) == 4:
                self.ref["object"]["sha"] = "b"*40
            return self.get(path)
        with self.assertRaises(ValueError):
            ci.verify(SHA, moved)


class Startup(unittest.TestCase):
    def report(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = entry.main(["--json", *args])
        record = json.loads(out.getvalue())
        self.assertFalse(record["launch_authorized"])
        return code, record

    def test_local_only(self):
        with patch.object(ci, "verify") as network, patch.object(env, "run") as install, \
                patch.object(entry, "snapshot", return_value=SHA), patch.object(entry, "git", return_value="dev"):
            code, data = self.report()
            self.assertEqual(code, 0)
            self.assertEqual(data["remote"], "unchecked")
            self.assertFalse(data["main_branch"])
            network.assert_not_called()
            install.assert_not_called()

    def test_no_git_or_dirty_never_installs(self):
        with patch.object(entry, "snapshot", side_effect=OSError("do-not-print")), \
                patch.object(env, "environment") as prepare:
            code, data = self.report("--install")
            self.assertEqual(code, 1)
            self.assertNotIn("do-not-print", str(data))
            self.assertNotIn("brief", data)
            prepare.assert_not_called()

    def test_checkpoint_rejects_feature_branch_and_drift(self):
        for values in (["topic"], ["main", "", "bootstrap.sh\0"]):
            with patch.object(entry, "git", side_effect=values), self.assertRaises(ValueError):
                entry.checkpoint(SHA, {"baseline": SHA})

    def test_remote_failure_redacted(self):
        with patch.object(entry, "snapshot", return_value=SHA), patch.object(entry, "checkpoint"), \
                patch.object(entry, "git", return_value="main"), patch.object(ci, "verify", side_effect=TimeoutError("secret")):
            code, data = self.report("--check-main")
            self.assertEqual(code, 1)
            self.assertNotIn("secret", str(data))
            self.assertEqual(data["failed_stage"], "github_main_ci")

    def test_changed_head_blocks(self):
        with patch.object(entry, "snapshot", side_effect=[SHA, "b"*40]), patch.object(entry, "git", return_value="main"):
            self.assertEqual(self.report()[1]["failed_stage"], "checkout_changed")

    def test_unmanaged_and_linked_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            dest = base / "env"
            dest.mkdir(mode=0o700)
            with self.assertRaises((OSError, ValueError)):
                env.environment(entry.ROOT, dest)
            self.assertEqual(list(dest.iterdir()), [])
            with self.assertRaises(ValueError):
                env.private(entry.ROOT / "forbidden", entry.ROOT)
            if os.name != "nt":
                link = base / "link"
                link.symlink_to(dest, target_is_directory=True)
                with self.assertRaises(ValueError):
                    env.private(link, entry.ROOT)

    def test_wheels_are_offline(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(env, "run") as run:
            env.install(sys.executable, entry.ROOT, tmp)
            self.assertIn("--no-index", run.call_args_list[0].args)
            self.assertIn("--no-deps", run.call_args_list[0].args)
            self.assertNotIn("--index-url", run.call_args_list[0].args)

    def test_unc_rejected_before_io(self):
        for bad in (r"\\server\share", "//server/share", r"\\?\UNC\server\share", r"\\.\device"):
            with patch.object(Path, "is_dir") as probe, self.assertRaises(ValueError):
                try:
                    env.install(sys.executable, entry.ROOT, bad)
                finally:
                    probe.assert_not_called()

    def test_invalid_combinations(self):
        for args in (["--fetch"], ["--wheels", "x", "--install"], ["--inst"]):
            process = subprocess.run([sys.executable, "-I", "-B", "-S", entry.__file__, *args],
                                     capture_output=True, timeout=20)
            self.assertEqual(process.returncode, 2)


if __name__ == "__main__":
    unittest.main()
