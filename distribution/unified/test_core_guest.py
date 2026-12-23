"""Private staged files and a real offline registry. No guest boot.
私有暂存文件与真实离线注册表，不启动来宾。
"""
from contextlib import nullcontext, redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import core_guest as guest


_RAW = b'{"api":1,"id":"org.demo.meter","capability":"memory.read","view":"available_mib"}'
_RESULT = dict(id="org.demo.meter", view="available_mib", value=42, task="app.1")


@unittest.skipUnless(sys.platform == "linux", "Linux guest registry / Linux 来宾注册表")
class CoreGuest(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.state = base / "state"
        self.state.mkdir(mode=0o700)
        self.root = self.state / "registry"
        self.app, self.pin = self.state / "app", self.state / "pin"
        self.seed(_RAW)
        # Keep real filesystem ownership checks. Only adapt the expected guest IDs.
        # 保留真实文件属主检查，仅对测试调整预期的来宾身份。
        self.assertEqual(guest._IDENTITY, (1101, 1101))
        self.enterContext(patch.multiple(guest, _STATE=self.state,
                                         _IDENTITY=(os.geteuid(), os.getegid())))
        self.run_app = self.enterContext(patch.object(guest.app_runtime, "run", return_value=_RESULT))

    def seed(self, raw):
        self.app.write_bytes(raw)
        self.app.chmod(0o600)
        self.pin.write_bytes(sha256(raw).hexdigest().encode("ascii"))
        self.pin.chmod(0o600)

    def invoke(self, stage=None, result=None):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            status = guest.main()
        self.assertEqual(status, int(stage is not None))
        self.assertEqual(err.getvalue(), "")
        if stage:
            self.assertEqual(out.getvalue(), f"PAOS_CORE_ERROR {stage}\n")
        else:
            self.assertEqual(out.getvalue(), "PAOS_CORE " + json.dumps(result, sort_keys=True) + "\n")

    def test_install_launch_uninstall(self):
        """Install once and preserve runtime space. / 仅安装一次并保留运行时空间。"""
        raw = _RAW.ljust(1024)
        self.seed(raw)
        self.app.chmod(0o400)
        self.pin.chmod(0o400)
        sibling = self.state / "runtime"
        sibling.mkdir(mode=0o700)

        def run(installed, pin, *, lease_fd):
            self.assertEqual(os.fstat(lease_fd).st_ino, self.root.stat().st_ino)
            self.assertEqual(installed, raw)
            self.assertEqual(pin, sha256(raw).hexdigest())
            self.assertEqual(self.root.stat().st_mode & 0o7777, 0o700)
            with self.assertRaises(OSError):
                guest.app_registry.uninstall(self.root, pin)
            return _RESULT

        self.run_app.side_effect = run
        self.invoke(result=_RESULT)
        self.assertEqual(list(self.root.iterdir()), [])
        self.assertTrue(sibling.is_dir())
        self.invoke("registry")
        self.run_app.assert_called_once()

    def test_total_memory(self):
        """Check the total-memory view. / 检查总内存视图。"""
        self.seed(_RAW.replace(b"available_mib", b"total_mib"))
        self.run_app.return_value = dict(_RESULT, view="total_mib", value=65536)
        self.invoke(result=self.run_app.return_value)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_wrong_identity_or_state(self):
        """Reject wrong IDs or public state. / 拒绝身份错误或公开目录。"""
        with patch.object(guest, "_IDENTITY", (-1, -1)):
            self.invoke("identity")
        self.state.chmod(0o755)
        self.invoke("registry")
        self.assertFalse(self.root.exists())
        self.run_app.assert_not_called()

    def test_input_bounds_before_install(self):
        """Bound both inputs before installation. / 安装前限制两份输入。"""
        for raw in (b"", _RAW.ljust(1025), b"\xff"):
            self.seed(raw)
            self.invoke("manifest")
        self.seed(_RAW)
        for raw in (b"", self.pin.read_bytes()+b"\n", b"\xff"*64):
            self.pin.write_bytes(raw)
            self.invoke("pin")
        for raw in (b"a"*63, b"a"*64, b"0"*64):
            self.pin.write_bytes(raw)
            self.invoke("verify")
        self.seed(_RAW.replace(b"memory.read", b"private"))
        self.invoke("verify")
        self.assertFalse(self.root.exists())
        self.run_app.assert_not_called()

    def test_private_single_link_regular_files(self):
        """Reject public files, aliases and pipes. / 拒绝公开文件、硬链接和管道。"""
        self.pin.chmod(0o644)
        self.invoke("pin")
        self.pin.chmod(0o600)
        alias = self.state / "alias"
        alias.hardlink_to(self.pin)
        self.invoke("pin")
        alias.unlink()
        self.app.unlink()
        os.mkfifo(self.app)
        self.invoke("manifest")
        self.run_app.assert_not_called()

    def test_reject_final_symlink(self):
        """Never follow a symbolic link. / 禁止跟随符号链接。"""
        self.app.unlink()
        self.app.symlink_to(self.pin)
        self.invoke("manifest")
        self.run_app.assert_not_called()

    def test_install_failure_does_not_uninstall(self):
        """Keep an uncertain installation for diagnosis. / 保留未决安装供诊断。"""
        with (patch.object(guest.app_registry, "install", side_effect=OSError("private")),
              patch.object(guest.app_registry, "uninstall") as remove):
            self.invoke("install")
            remove.assert_not_called()
        self.run_app.assert_not_called()

    def test_load_substitution(self):
        """Reject changed bytes before launch. / 运行前拒绝字节变化。"""
        with patch.object(guest.app_registry, "leased", return_value=nullcontext((_RAW+b" ", 0))):
            self.invoke("load")
        self.run_app.assert_not_called()
        self.assertEqual(list(self.root.iterdir()), [])

    def test_worker_failure_still_uninstalls(self):
        """Clean up after a failed worker. / 工作进程失败后仍卸载。"""
        self.run_app.side_effect = RuntimeError("private")
        self.invoke("runtime")
        self.run_app.assert_called_once()
        self.assertEqual(list(self.root.iterdir()), [])

    def test_uninstall_failure_withholds_receipt(self):
        """Withhold success on uncertain removal. / 卸载未决时不报告成功。"""
        with patch.object(guest.app_registry, "uninstall", side_effect=OSError("private")) as remove:
            self.invoke("uninstall")
            remove.assert_called_once()
        self.run_app.assert_called_once()
        self.assertEqual((self.root / "app.json").read_bytes(), _RAW)

    def test_untrusted_output(self):
        """Validate the entire receipt. / 核对完整回执。"""
        for change in (dict(id="private"), dict(view="total_mib"), dict(task="app.2"),
                       dict(value=True), dict(value=-1), dict(value=65537), dict(extra="private")):
            self.run_app.return_value = dict(_RESULT, **change)
            self.invoke("receipt")
            self.root.rmdir()
        self.seed(_RAW.replace(b"available_mib", b"total_mib"))
        self.run_app.return_value = dict(_RESULT, view="total_mib", value=0)
        self.invoke("receipt")
