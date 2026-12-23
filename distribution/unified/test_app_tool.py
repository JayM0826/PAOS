"""Private Linux registry CLI tests. / Linux 私有注册表命令行测试。"""
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import app_tool


RAW = b'{"api":1,"id":"org.demo.meter","capability":"memory.read","view":"available_mib"}'
PIN = sha256(RAW).hexdigest()


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "unprivileged Linux")
class Operator(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root = base / "registry"
        self.root.mkdir(mode=0o700)
        self.source = base / "private-input"
        self.source.write_bytes(RAW)
        self.cli = str(Path(sys.executable).resolve())
        self.install = ["install", str(self.root), str(self.source), "--pin", PIN]
        self.run_args = ["run", str(self.root), "--pin", PIN, "--cli", self.cli]
        self.remove = ["remove", str(self.root), "--pin", PIN]

    def invoke(self, args, expected=None):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = app_tool.main(args)
        if expected is None:
            self.assertEqual(code, 1)
            self.assertEqual(out.getvalue(), "")
            self.assertEqual(err.getvalue(), "Application operation failed / 应用操作失败\n")
        else:
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out.getvalue()), expected)
            self.assertEqual(err.getvalue(), "")

    def test_private_install_run_remove(self):
        """Use the real registry and a controlled runtime reply. / 实际注册表与受控运行回执。"""
        keep = self.root / "keep"
        keep.write_bytes(b"asset")
        self.invoke(self.install, {"status": "installed"})
        self.invoke(self.install)
        self.invoke(self.remove[:-1] + ["0"*64])
        result = dict(id="org.demo.meter", view="available_mib", value=0, task="app.1")
        with patch("distribution.unified.app_runtime.run", return_value=result) as run:
            self.invoke(self.run_args, dict(status="done", view="available_mib", value=0))
            self.invoke(self.remove, {"status": "removed"})
            self.invoke(self.run_args)
            run.assert_called_once_with(RAW, PIN, cli=self.cli, lease_fd=run.call_args.kwargs["lease_fd"])
        self.assertEqual(list(self.root.iterdir()), [keep])
        self.assertEqual(keep.read_bytes(), b"asset")

    def test_remove_blocked_until_runtime_exits(self):
        """Keep the registry locked across execution. / 整个执行期间保持注册表锁。"""
        self.invoke(self.install, {"status": "installed"})

        def running(raw, pin, *, cli, lease_fd):
            self.assertEqual(os.fstat(lease_fd).st_ino, self.root.stat().st_ino)
            self.invoke(self.remove)
            return dict(id="org.demo.meter", view="available_mib", value=7, task="app.1")

        with patch("distribution.unified.app_runtime.run", side_effect=running):
            self.invoke(self.run_args, dict(status="done", view="available_mib", value=7))
        self.invoke(self.remove, {"status": "removed"})

    def test_bad_inputs_never_install(self):
        """Reject unreviewed input, links and devices. / 拒绝未审核输入、链接及设备。"""
        self.invoke(self.install[:-1] + ["0"*64])
        self.root.chmod(0o755)
        self.invoke(self.install)
        self.root.chmod(0o700)
        with patch.object(os, "geteuid", return_value=0):
            self.invoke(self.install)
        for data in (b"", RAW + b" ", RAW.ljust(1025)):
            self.source.write_bytes(data)
            self.invoke(self.install)
        self.source.unlink()
        self.source.symlink_to(self.root)
        self.invoke(self.install)
        self.source.unlink()
        os.mkfifo(self.source)
        self.invoke(self.install)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_explicit_trusted_executable_only(self):
        self.invoke(self.install, {"status": "installed"})
        link = self.root.parent / "link"
        link.symlink_to(self.cli)
        with patch("distribution.unified.app_runtime.run") as run:
            for path in ("relative", str(self.root), str(self.source), str(link), "/dev/null"):
                self.invoke(self.run_args[:-1] + [path])
            self.invoke(self.run_args[:-2])
            self.invoke(self.run_args + ["--cli", self.cli])
            self.invoke(self.run_args[:2] + ["--pin", PIN, "--pin", PIN])
            self.invoke(self.run_args[:3] + ["0"*64] + self.run_args[4:])
            run.assert_not_called()

    def test_reject_untrusted_output_and_redact_errors(self):
        self.invoke(self.install, {"status": "installed"})
        ok = dict(id="org.demo.meter", view="available_mib", value=21, task="app.1")
        with patch("distribution.unified.app_runtime.run") as run:
            for change in (dict(task="private"), dict(id="private"), dict(view="total_mib"),
                           dict(value=True), dict(value=-1), dict(value=10**10), dict(extra="private")):
                run.return_value = dict(ok, **change)
                self.invoke(self.run_args)
            run.side_effect = RuntimeError("private")
            self.invoke(self.run_args)

    @unittest.skipUnless(os.getenv("PAOS_CORE_CLI"), "trusted Core required")
    def test_trusted_core_process(self):
        """Explicitly selected Linux Core only. / 仅使用显式指定的 Linux 核心。"""
        self.invoke(self.install, {"status": "installed"})
        result = subprocess.run([sys.executable, "-B", "-m", "distribution.unified.app_tool",
                                 *self.run_args[:-1], os.environ["PAOS_CORE_CLI"]],
                                capture_output=True, timeout=60, check=True)
        data = json.loads(result.stdout)
        self.assertEqual(data["status"], "done")
        self.assertEqual(data["view"], "available_mib")
        self.assertIs(type(data["value"]), int)
        self.assertEqual(result.stderr, b"")
        self.invoke(self.remove, {"status": "removed"})
