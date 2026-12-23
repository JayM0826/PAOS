"""Real journal on disposable files. No host devices or guest boots.
临时普通文件上的真实日志，不接触宿主设备，不启动来宾。
"""
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import stat
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from . import recovery_guest as guest


class Cut(BaseException):
    """Stand in for a host power cut. / 模拟宿主切断电源。"""


@unittest.skipUnless(sys.platform == "linux", "Linux virtual disk / Linux 虚拟盘")
class RecoveryGuest(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "test.img"
        self.path.write_bytes(guest.journal.blank())
        self.enterContext(patch.object(guest, "_DISK", self.path))
        self.admit = self.enterContext(patch.object(guest, "_admit", side_effect=lambda _: self.path.stat()))
        self.uid = self.enterContext(patch.object(os, "geteuid", return_value=1101))
        self.gid = self.enterContext(patch.object(os, "getegid", return_value=1101))
        self.runtime = self.enterContext(patch.object(guest.transaction.app_runtime, "run",
            return_value=dict(task="app.1", id="org.demo.meter", view="available_mib", value=412)))

    def invoke(self, mode, error=None, cut=None):
        with (patch.dict(os.environ, PAOS_RECOVERY=mode), redirect_stdout(StringIO()) as out,
              redirect_stderr(StringIO()) as err, patch.object(guest.signal, "pause", side_effect=Cut)):
            if cut:
                self.assertRaises(Cut, guest.main)
            else:
                self.assertEqual(guest.main(), int(error is not None))
        self.assertEqual(err.getvalue(), "")
        raw = out.getvalue()
        if cut:
            self.assertEqual(raw, "PAOS_CUT "+cut+"\n")
        elif error:
            self.assertEqual(raw, "PAOS_RECOVERY_ERROR "+error+"\n")
        else:
            result = json.loads(raw.removeprefix("PAOS_RECOVERY "))
            self.assertEqual(raw, "PAOS_RECOVERY "+json.dumps(result, sort_keys=True)+"\n")
            return result

    def test_seed_and_read_only(self):
        """Verify the seven public fields and a read-only reopen. / 核对七个公开字段及只读重开。"""
        result = self.invoke("seed")
        before = self.path.read_bytes()
        with self.path.open("rb") as disk:
            state = guest.transaction.restore(disk.fileno())
        self.assertEqual(result, dict(generation=1, identity_hash=sha256(state["identity"].encode()).hexdigest(),
                                      pin=sha256(guest._METER).hexdigest(), allowed=True, task="pending",
                                      result=None, file_hash=sha256(b"before").hexdigest()))
        with patch.object(os, "pwrite") as write, patch.object(os, "open", wraps=os.open) as opened:
            self.assertEqual(self.invoke("check"), result)
            write.assert_not_called()
            flags = opened.call_args.args[1]
            self.assertEqual(flags & os.O_ACCMODE, os.O_RDONLY)
            self.assertTrue(flags & os.O_EXCL)
        self.invoke("seed", error="seed")
        self.assertTrue(self.path.read_bytes() == before)
        self.runtime.assert_not_called()

    def test_both_cuts(self):
        """Reopen on each side of the marker sync. / 分别在提交标记同步前后重开。"""
        seed = self.invoke("seed")
        self.invoke("prepare", cut="prepared")
        self.assertEqual(self.invoke("check"), seed)
        self.invoke("commit", cut="committed")
        result = dict(seed, generation=2, allowed=False, task="cancelled",
                      file_hash=sha256(b"after").hexdigest())
        self.assertEqual(self.invoke("check"), result)
        before = self.path.read_bytes()
        for mode in ("execute", "prepare", "commit", "seed"):
            self.invoke(mode, error=mode)
        self.assertTrue(self.path.read_bytes() == before)
        self.runtime.assert_not_called()

    def test_execute_once(self):
        """Consume permission before execution. / 执行前先消耗权限。"""
        seed = self.invoke("seed")
        expected = dict(seed, generation=3, allowed=False, task="done", result=412)
        self.assertEqual(self.invoke("execute"), expected)
        self.assertEqual(self.invoke("check"), expected)
        self.invoke("execute", error="execute")
        self.runtime.assert_called_once_with(guest._METER, guest._PIN)

    def test_unknown_latches(self):
        """An interrupted execution cannot replay. / 未决执行禁止重放。"""
        seed = self.invoke("seed")
        self.runtime.side_effect = RuntimeError("private")
        self.invoke("execute", error="execute")
        self.assertEqual(self.invoke("check"), dict(seed, generation=2, task="uncertain", allowed=False))
        self.invoke("execute", error="execute")
        self.runtime.assert_called_once()

    def test_missing_or_corrupt(self):
        """Refuse missing state or damaged media. / 缺少状态或介质损坏即拒绝。"""
        self.invoke("check", error="check")
        for raw in (bytes(guest.journal.SIZE), guest.journal.blank()[:-1],
                    guest.journal.blank()[:-1]+b"x"):
            self.path.write_bytes(raw)
            self.invoke("seed", error="disk" if raw[-1:] != b"x" else "seed")
            self.assertTrue(self.path.read_bytes() == raw)

    def test_no_dispatch_on_changed_fixture(self):
        """Reject another file set or declaration. / 拒绝其他文件集或声明。"""
        self.invoke("seed")
        with self.path.open("rb") as disk:
            original = guest.transaction.restore(disk.fileno())
        other = original["app"].replace("available_mib", "total_mib")
        for change in (dict(files={"demo": "after"}), dict(generation=2),
                       dict(app=other, pin=sha256(other.encode()).hexdigest())):
            with patch.object(guest.transaction, "restore", return_value=dict(original, **change)):
                self.invoke("execute", error="execute")
        self.runtime.assert_not_called()

    def test_identity_and_mode(self):
        """Fail before opening any disk. / 在打开磁盘前拒绝。"""
        self.invoke("other", error="mode")
        self.uid.return_value = 0
        self.invoke("seed", error="identity")
        self.uid.return_value = 1101
        self.gid.return_value = 0
        self.invoke("seed", error="identity")
        self.admit.assert_not_called()

    def test_no_success_after_close_error(self):
        """A failed close withholds the receipt. / 关闭失败时不报告成功。"""
        close = os.close

        def fail(fd):
            close(fd)
            raise OSError("private")

        self.invoke("seed")
        with patch.object(os, "close", side_effect=fail):
            self.invoke("check", error="close")


@unittest.skipUnless(sys.platform == "linux", "Linux sysfs / Linux 设备属性")
class Admission(unittest.TestCase):
    def test_fixed_device_only(self):
        """Simulate sysfs without opening any device. / 模拟设备属性，不打开设备。"""
        info = SimpleNamespace(st_mode=stat.S_IFBLK | 0o600, st_uid=1101, st_gid=1101,
                               st_rdev=os.makedev(254, 0))
        block = guest._BLOCK
        data = {Path("/role"): b"desktop\n", Path("/sys/class/dmi/id/sys_vendor"): b"QEMU\n",
                block/"serial": b"paos-recover-240", block/"size": b"2048\n", block/"ro": b"0\n",
                block/"device/device": b"0x0002\n", block/"dev": b"254:0\n"}
        with (patch.object(Path, "read_bytes", lambda path: data[path]), patch.object(Path, "lstat", return_value=info),
              patch.object(Path, "is_file", return_value=True), patch.object(Path, "glob", return_value=[block]),
              patch.object(os, "open", side_effect=AssertionError) as opened):
            self.assertIs(guest._admit(False), info)
            for key in data:
                with patch.dict(data, {key: b"wrong"}):
                    self.assertRaises(ValueError, guest._admit, False)
            with patch.object(Path, "glob", return_value=[block, block.parent/"vdb"]):
                self.assertRaises(ValueError, guest._admit, False)
            info.st_mode = stat.S_IFREG | 0o600
            self.assertRaises(ValueError, guest._admit, False)
            opened.assert_not_called()
