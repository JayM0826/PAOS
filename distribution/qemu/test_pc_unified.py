"""Cross the shell and PC entry points with one synthetic CLI reply.
用同一个模拟命令行结果核对两种入口。仅运行控制台脚本和本地 C 策略，不启动访客。
"""
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

if __package__:
    from . import test_guest_route as shell
else:
    import test_guest_route as shell


HERE = Path(__file__).resolve().parent
PC = HERE.parent / "pc"


@unittest.skipUnless(PC.is_dir(), "standalone QEMU source subset has no PC guest")
@unittest.skipUnless(shutil.which("gcc") and sys.platform in ("linux", "win32"), "needs GCC or MinGW")
class SharedCommand(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # CI runs this directory before the PC container exists. The policy
        # fixture uses only the standard library, with no Pillow or QEMU.
        # 直接复用 C 策略夹具，不要求图形库、仿真器或已编译的 Rust 命令。
        spec = importlib.util.spec_from_file_location("pc_policy_fixture", PC / "test_query.py")
        policy = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(policy)
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.exe = policy.compile_c(folder.name, "policy", policy.POLICY)
        cls.reply = policy.response().encode("ascii")

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.db = self.root / "state/paos/pilot.db"
        self.db.parent.mkdir(parents=True)
        self.db.write_bytes(b"unrelated legacy state")

    def pc(self, keys, reply):
        # Only pipes. No terminal, serial channel, service socket or database argument.
        result = subprocess.run([self.exe, keys], cwd=self.root, input=reply, capture_output=True,
                                timeout=15, check=True)
        self.assertEqual(result.stderr, b"")
        self.assertEqual(self.db.read_bytes(), b"unrelated legacy state")
        self.assertEqual(list(self.db.parent.iterdir()), [self.db])
        return result.stdout.splitlines()[-1]

    def test_shell_envelope_is_not_pc_consent(self):
        guest = (HERE / "console.sh").read_text(encoding="utf-8").replace("/state", "./state")
        (self.root / "guest").write_bytes(guest.encode("utf-8"))
        env = dict(os.environ, SUCCESS=self.reply.decode("ascii"), STATUS_JSON=shell.STATUS.decode())
        env.pop("BASH_ENV", None)
        result = subprocess.run([shell.BASH, "--noprofile", "--norc", "-c", shell.HARNESS,
                                 "fixture", "cr", "console-resume"], env=env, cwd=self.root,
                                input=b"route show memory usage\rstatus\rquit\r",
                                capture_output=True, timeout=120, check=True)
        self.assertEqual(result.stderr, b"")
        calls = (self.root / "calls").read_bytes().splitlines()
        self.assertEqual(calls, [b"route-standard|" + b"show memory usage".hex().encode(),
                                 b"./state/paos/pilot.db status|"])
        route, status, quit_line = [s for s in result.stdout.splitlines() if s.startswith(b"PAOS_REPLY ")]
        self.assertEqual(route + b"\n", b"PAOS_REPLY route " + self.reply)
        self.assertEqual(status, b"PAOS_REPLY status " + shell.STATUS)
        self.assertEqual(quit_line, b"PAOS_REPLY quit null")
        # The PC accepts a raw standard result and still requires a local Y.
        # 外层路由帧、旧状态和本机操作权限不能互换。
        self.assertEqual(self.pc("ay", self.reply), b"calls=1 reads=1")
        for foreign in (route, status, shell.STATUS, quit_line):
            with self.subTest(frame=foreign):
                self.assertEqual(self.pc("ay", foreign + b"\n"), b"calls=1 reads=0")

    def test_pc_restart_does_not_resume_a_pending_grant(self):
        self.assertEqual(self.pc("a", self.reply), b"calls=1 reads=0")
        self.assertEqual(self.pc("y", self.reply), b"calls=0 reads=0")
        self.db.unlink()
        self.db.parent.rmdir()
        (self.root / "state").rmdir()
        result = subprocess.run([self.exe, "ay"], cwd=self.root, input=self.reply,
                                capture_output=True, timeout=15, check=True)
        self.assertEqual(result.stdout.splitlines()[-1], b"calls=1 reads=1")
        self.assertEqual(list(self.root.iterdir()), [])
