"""Disposable shared guest fixtures. / 仅用临时文件测试共享来宾。"""
import os
from pathlib import Path
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from ..standalone import guest as console
from . import meter_guest as guest


@unittest.skipUnless(sys.platform == "linux", "Linux guest / Linux 来宾")
class SharedGuest(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.disk = root / "volume"
        self.disk.write_bytes(guest.journal.blank())
        self.enterContext(patch.dict(os.environ, {"PAOS_SHARED": "1"}, clear=True))
        self.enterContext(patch.object(guest, "_DISK", self.disk))
        self.enterContext(patch.object(guest, "_identity"))
        self.enterContext(patch.object(guest, "_admit", side_effect=self.disk.stat))
        inputs = {"app": guest.recovery_guest._METER, "pin": guest.recovery_guest._PIN.encode()}
        self.enterContext(patch.object(guest.core_guest, "_read", side_effect=lambda name, limit: inputs[name]))

    def test_desktop_reopen(self):
        with guest.open_shared() as (files, meter):
            files.save("a", "one")
            self.assertRaises(ValueError, files.folder, "root")
            with patch.object(Path, "is_file", return_value=True):
                desk = console._workspace(files, meter)
            self.assertTrue(desk.local_disk and desk.shared)
            desk.handle("f8")
            self.assertEqual(desk.snapshot([])["documents"]["names"], ["a"])
            desk.handle("f9")
            desk.handle("i")
            self.assertEqual(desk.snapshot([])["meter"]["status"], "installed")
            files.folder("work").save("a", "two")
        with guest.open_shared() as (files, meter):
            self.assertEqual(files.load(), {"a": "one"})
            self.assertEqual(files.folder("work").load(), {"a": "two"})
            self.assertEqual(meter.snapshot()["status"], "installed")

    def test_ai_session(self):
        # Route through the console after reopening. No live provider or device.
        # 重开卷后经控制台执行，不使用真实服务商或设备。
        from ..inference.provider import Reply
        from ..standalone import panel
        from . import doc_task

        with patch.dict(os.environ, {"PAOS_AI": "1", "PAOS_KEYBOARD": "1"}, clear=True):
            with guest.open_shared(intelligence=True) as (files, _):
                files.save("demo", "show memory")
                service = doc_task.Service(files._pages, self.fail)
                self.assertTrue(service.handle("g"))
                self.assertTrue(service.handle("r"))
                self.assertTrue(doc_task.dispatch(files._pages, lambda _: Reply("system", 40, 2)))

            with (patch.object(os, "geteuid", return_value=1101), patch.object(Path, "is_file", return_value=True),
                  patch.object(console, "Client"), patch.object(console, "Session") as sessions,
                  patch.object(console, "memory", return_value=(8, 6)), patch.object(panel, "Keyboard") as keys,
                  patch.object(panel, "show") as show, patch("builtins.print") as serial):
                session = sessions.return_value
                session.count = 0

                def measure():
                    session.count += 1
                    return 8, 5

                session.measure.side_effect = measure
                keys.return_value.read.side_effect = ["f8", "a", "r", "r", "f7", "esc", "esc", "q"]
                console.run()
                session.measure.assert_called_once_with()
                self.assertEqual(show.call_args.args[0]["tasks"], 1)
                reports = [call.args[1] for call in serial.call_args_list if call.args[0] == "PAOS_AI"]
                self.assertEqual(len(reports), 3)
                self.assertIn('"result": 5', reports[1])
                self.assertIn('"denied": true', reports[2])

    def test_first_write_interrupt(self):
        with (patch.dict(os.environ, {"PAOS_SHARED_CUT": "1"}),
              patch.object(guest.signal, "pause", side_effect=KeyboardInterrupt) as pause,
              patch("builtins.print") as report, guest.open_shared() as (files, meter)):
            pause.assert_not_called()
            self.assertRaises(KeyboardInterrupt, files.save, "a", "one")
            report.assert_called_once_with("PAOS_SHARED_CUT prepared", flush=True)
            pause.assert_called_once()
        with guest.open_shared() as (files, meter):
            self.assertEqual(files.load(), {})
            self.assertEqual(meter.snapshot()["status"], "absent")


@unittest.skipUnless(sys.platform == "linux", "Linux guest / Linux 来宾")
class Admission(unittest.TestCase):
    def test_exclusive_identity(self):
        info = SimpleNamespace(st_mode=stat.S_IFDIR | 0o700, st_uid=1101)
        with (patch.dict(os.environ, {"PAOS_SHARED": "1"}, clear=True),
              patch.object(os, "geteuid", return_value=1101), patch.object(os, "getegid", return_value=1101),
              patch.object(Path, "lstat", return_value=info)):
            guest._identity(shared=True)
            self.assertRaises(ValueError, guest._identity)
            for name in ("PAOS_SHARED", "PAOS_SHARED_CUT", "PAOS_LOCAL_DISK", "PAOS_RECOVERY", "PAOS_METER"):
                with patch.dict(os.environ, {name: "0" if name.startswith("PAOS_SHARED") else "1"}):
                    self.assertRaises(ValueError, guest._identity, shared=True)
            with patch.dict(os.environ, {"PAOS_SHARED_CUT": "1"}):
                guest._identity(shared=True)

    def test_ai_identity(self):
        info = SimpleNamespace(st_mode=stat.S_IFDIR | 0o700, st_uid=1101)
        with (patch.dict(os.environ, {"PAOS_AI": "1"}, clear=True),
              patch.object(os, "geteuid", return_value=1101), patch.object(os, "getegid", return_value=1101),
              patch.object(Path, "lstat", return_value=info)):
            guest._identity(shared=True, intelligence=True)
            self.assertRaises(ValueError, guest._identity)
            self.assertRaises(ValueError, guest._identity, shared=True)
            self.assertRaises(ValueError, guest._identity, intelligence=True)
            with patch.dict(os.environ, {"PAOS_AI": "270"}):
                guest._identity(shared=True, intelligence=True)
                self.assertRaises(ValueError, guest._identity, shared=True)
                with patch.object(os, "geteuid", return_value=0):
                    self.assertRaises(ValueError, guest._identity, shared=True, intelligence=True)
            for name in ("PAOS_AI", "PAOS_SHARED", "PAOS_SHARED_CUT", "PAOS_LOCAL_DISK", "PAOS_RECOVERY", "PAOS_METER"):
                with patch.dict(os.environ, {name: "0" if name == "PAOS_AI" else "1"}):
                    self.assertRaises(ValueError, guest._identity, shared=True, intelligence=True)

    @unittest.skipUnless(Path("/bin/busybox").is_file(), "Linux BusyBox")
    def test_pid1_profiles(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        init = Path(console.__file__).with_name("init.sh").read_text()
        source = (init[init.index("unset PAOS_LOCAL_DISK"):init.index("local_disk=no")]
                  + init[init.index("local_volume()"):init.index("eligible()")]
                  + init[init.index("core_lab=no"):init.index("while read -r module")])
        for path in ("standalone-init", "role", "sys/", "dev/", "drivers/"):
            source = source.replace("/"+path, "./"+path)
        source = (source.replace("[ -b ", "[ -f ").replace("/busybox insmod", ":")
                  .replace("/busybox chmod", ":").replace("/busybox chown", ":")
                  .replace("/busybox ", "/bin/busybox "))
        script = ('set -eu\nfail() { echo "$1"; exit 0; }\nlocal_disk=$1\n'
                  + source + '\nlocal_volume\necho "$core_lab ${PAOS_SHARED-0} ${PAOS_SHARED_CUT-0} '
                  '${PAOS_METER-0} ${PAOS_LOCAL_DISK-0} ${PAOS_RECOVERY-0} ${PAOS_AI-0}"')
        fields = {"role": "desktop", "standalone-init": "", "sys/class/dmi/id/sys_vendor": "QEMU",
                  "sys/block/vda/device/device": "0x0002", "sys/block/vda/size": "2048",
                  "sys/block/vda/ro": "0", "dev/vda": "PAOS-JOURNAL-V1"}
        for path, value in fields.items():
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_text(value+"\n")

        def run(tag, local="yes", serial="paos-shared-250"):
            (root / "sys/class/dmi/id/product_serial").write_text(tag+"\n")
            (root / "sys/block/vda/serial").write_text(serial+"\n")
            env = dict(PAOS_AI="1", PAOS_SHARED="1", PAOS_SHARED_CUT="1", PAOS_LOCAL_DISK="1",
                       PAOS_METER="1", PAOS_RECOVERY="x")
            return subprocess.run(["/bin/busybox", "sh", "-c", script, "sh", local], cwd=root, check=True,
                                  env=env, capture_output=True, timeout=3, text=True).stdout.strip()

        self.assertEqual(run("PAOS-SHARED-250"), "yes 1 0 0 0 0 0")
        self.assertEqual(run("PAOS-SHARED-250-cut"), "yes 1 1 0 0 0 0")
        self.assertEqual(run("PAOS-METER-245", serial="paos-meter-245"), "yes 0 0 1 0 0 0")
        self.assertEqual(run("PAOS-SHARED-250-cut", "no"), "local-identity")
        self.assertEqual(run("PAOS-SHARED-250-unknown"), "local-identity")
        self.assertEqual(run("PAOS-SHARED-250", serial="paos-meter-245"), "local-identity")
        self.assertEqual(run("PAOS-METER-245"), "local-identity")
        self.assertEqual(run("PAOS-AI-290", serial="paos-ai-290"), "yes 0 0 0 0 0 290")
        self.assertEqual(run("PAOS-AI-290", serial="paos-ai-280"), "local-identity")
        self.assertEqual(run("PAOS-AI-280", serial="paos-ai-290"), "local-identity")
        self.assertEqual(run("PAOS-AI-280", serial="paos-ai-280"), "yes 0 0 0 0 0 280")
        self.assertEqual(run("PAOS-AI-280", serial="paos-ai-270"), "local-identity")
        self.assertEqual(run("PAOS-AI-270", serial="paos-ai-280"), "local-identity")
        self.assertEqual(run("PAOS-AI-270", serial="paos-ai-270"), "yes 0 0 0 0 0 270")
        self.assertEqual(run("PAOS-AI-270", "no", "paos-ai-270"), "local-identity")
        self.assertEqual(run("PAOS-AI-270", serial="paos-ai-260"), "local-identity")
        self.assertEqual(run("PAOS-AI-260", serial="paos-ai-270"), "local-identity")
        self.assertEqual(run("PAOS-AI-260", serial="paos-ai-260"), "yes 0 0 0 0 0 1")
        self.assertEqual(run("PAOS-AI-260"), "local-identity")
        self.assertEqual(run("PAOS-AI-260", "no", "paos-ai-260"), "local-identity")
        self.assertEqual(run("PAOS-AI-260-cut", serial="paos-ai-260"), "local-identity")
        self.assertEqual(run("PAOS-SHARED-250", serial="paos-ai-260"), "local-identity")
