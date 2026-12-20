"""Synthetic Linux resource snapshots. / 构造 Linux 资源快照，不启动外部程序。"""
from dataclasses import FrozenInstanceError
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from . import hardware as hw

ROOT = "/sys/fs/cgroup"
GROUP = "/proc/self/cgroup"
MOUNTS = "/proc/self/mountinfo"
MEM = "/proc/meminfo"
GOOD = hw.Hardware("Linux", "x86_64", 1, 65536)


def snapshot():
    return {
        MEM: "MemTotal: 999999 kB\nMemAvailable:   120000 kB",
        GROUP: "0::/team/jobs",
        MOUNTS: "3 1 0:2 / /sys/fs/cgroup rw - cgroup2 cgroup rw",
        ROOT + "/cgroup.controllers": "cpu memory",
        ROOT + "/team/cpu.max": "250000 100000",
        ROOT + "/team/memory.max": str(96 * 1024**2),
        ROOT + "/team/memory.current": str(32 * 1024**2),
        ROOT + "/team/jobs/cpu.max": "max 100000",
        ROOT + "/team/jobs/memory.max": "max",
        ROOT + "/team/jobs/memory.current": "1024",
    }


class Limits(unittest.TestCase):
    def setUp(self):
        self.files = snapshot()
        self.enterContext(patch.object(hw.os, "uname", create=True,
                                       return_value=SimpleNamespace(sysname="Linux", machine="x86_64")))
        self.affinity = self.enterContext(patch.object(hw.os, "sched_getaffinity", create=True,
                                                       return_value={0, 2, 3}))
        self.enterContext(patch.object(hw, "_read", side_effect=self.read))

    def read(self, path, *args):
        if path not in self.files:
            raise FileNotFoundError(path)
        return self.files[path]

    def test_v2_tightest_parent_and_leaf(self):
        self.assertEqual(hw.probe(), hw.Hardware("Linux", "x86_64", 2, 65536))
        self.files[ROOT + "/team/jobs/cpu.max"] = "99999 100000"
        self.assertEqual(hw.probe().cpus, 0)
        self.files[ROOT + "/team/jobs/memory.max"] = "512"
        self.assertEqual(hw.probe().available_kib, 0)

    def test_namespace_root_limits_still_apply(self):
        self.files.update({ROOT + "/cgroup.type": "domain", ROOT + "/cpu.max": "100000 100000",
                           ROOT + "/memory.max": "67108864", ROOT + "/memory.current": "1"})
        self.assertEqual(hw.probe(), hw.Hardware("Linux", "x86_64", 1, 65535))
        self.assertFalse(hw.admits(hw.probe()))
        del self.files[ROOT + "/cpu.max"]
        with self.assertRaises(ValueError):
            hw.probe()

    def test_legacy_split_and_hybrid(self):
        self.files.update({
            GROUP: "1:cpu,cpuacct:/\n2:memory:/\n0::/",
            MOUNTS: "2 1 0:2 / /sys/fs/cgroup/cpu,cpuacct rw - cgroup cgroup rw,cpu,cpuacct\n"
                    "3 1 0:3 / /sys/fs/cgroup/memory rw - cgroup cgroup rw,memory\n"
                    "4 1 0:4 / /sys/fs/cgroup/unified rw - cgroup2 cgroup rw",
            ROOT + "/cpu,cpuacct/cpu.cfs_quota_us": "-1",
            ROOT + "/cpu,cpuacct/cpu.cfs_period_us": "100000",
            ROOT + "/memory/memory.limit_in_bytes": "9223372036854771712",
            ROOT + "/memory/memory.usage_in_bytes": "12345",
        })
        self.assertEqual(hw.probe(), hw.Hardware("Linux", "x86_64", 3, 120000))
        self.files[ROOT + "/cpu,cpuacct/cpu.cfs_quota_us"] = "100000"
        self.files[ROOT + "/memory/memory.limit_in_bytes"] = str(65536 * 1024 + 12345)
        self.assertEqual(hw.probe(), GOOD)
        del self.files[ROOT + "/memory/memory.usage_in_bytes"]
        with self.assertRaises(ValueError):
            hw.probe()

    def test_bad_measurements_cannot_enable_local_inference(self):
        for path, value in (
            (MEM, "MemTotal: 999999 kB"), (MEM, "MemAvailable: 100000 MB"),
            (MEM, self.files[MEM] + "\nMemAvailable: 200000 kB"),
            (GROUP, ""), (GROUP, "0::/team/../other"), (GROUP, "0::/\n0::/team/jobs"),
            (MOUNTS, self.files[MOUNTS].replace(" / ", " /hidden ")), (MOUNTS, ""),
            (ROOT + "/cgroup.controllers", "memory"), (ROOT + "/team/memory.max", "-1"),
            (ROOT + "/team/jobs/cpu.max", "max 0"), (ROOT + "/team/jobs/cpu.max", "max"),
            (ROOT + "/team/cpu.max", "nan 100000"),
            (ROOT + "/team/memory.current", "18446744073709551616"),
        ):
            with self.subTest(path=path, value=value), patch.dict(self.files, {path: value}):
                with self.assertRaises(ValueError):
                    hw.probe()
        del self.files[ROOT + "/team/jobs/cpu.max"]
        with self.assertRaises(ValueError):
            hw.probe()

    def test_mid_probe_affinity_change(self):
        self.affinity.side_effect = [{0, 1}, {0}]
        with self.assertRaises(ValueError):
            hw.probe()


class LocalAdmission(unittest.TestCase):
    def test_admission_is_narrow_and_immutable(self):
        with self.assertRaises(FrozenInstanceError):
            GOOD.cpus = 9
        self.assertTrue(hw.admits(GOOD))
        self.assertTrue(hw.admits(hw.Hardware("Linux", "aarch64", 4, 65536)))
        for args in (("Windows", "x86_64", 8, 99999), ("Linux", "i686", 1, 65536),
                     ("Linux", "x86_64", 0, 65536), ("Linux", "x86_64", 1, 65535)):
            self.assertFalse(hw.admits(hw.Hardware(*args)))
        for args in (("Linux", "", 2, 65536), ("Linux", "x86_64", True, 65536),
                     ("Linux", "x86_64", 1, 65536.0), ("Linux", "aarch64", 4, -1)):
            with self.assertRaises(ValueError):
                hw.Hardware(*args)
        with self.assertRaises(ValueError):
            hw.admits(None)

    def test_incomplete_or_damaged_measurements_do_not_admit(self):
        self.assertFalse(hw.admits(object.__new__(hw.Hardware)))
        damaged = hw.Hardware("Linux", "aarch64", 1, 65536)
        object.__setattr__(damaged, "cpus", True)
        self.assertFalse(hw.admits(damaged))
        object.__delattr__(damaged, "available_kib")
        self.assertFalse(hw.admits(damaged))

    @unittest.skipUnless(os.name == "posix", "Unix file-mode checks")
    def test_reject_unsafe_executable(self):
        with TemporaryDirectory() as folder:
            path = Path(folder).resolve() / "paos"
            path.write_bytes(b"fixture")
            path.chmod(0o777)
            with self.assertRaises(ValueError):
                hw._executable(str(path))
            path.chmod(0o700)
            with self.assertRaises(ValueError):
                hw._executable(str(path))
            path.write_bytes(b"\x7fELF\x02\x01")
            hw._executable(str(path))
            alias = path.parent / "unreviewed"
            alias.mkdir()
            (alias / "paos").symlink_to(path)
            for bad in ("paos", str(alias / "paos"), str(path) + "/../paos"):
                with self.assertRaises(ValueError):
                    hw._executable(bad)


class LocalDispatch(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(hw, "_executable"))
        self.probe = self.enterContext(patch.object(hw, "probe", return_value=GOOD))
        self.run = self.enterContext(patch.object(hw.subprocess, "run"))
        self.data = dict(mode="LOCAL_INTENT", profile="context", budget_kib=8192,
                         estimated_kib=8192, elapsed_us=1, label="system")
        self.run.return_value.stdout = json.dumps(self.data).encode() + b"\n"

    def classify(self, prompt="显示内存用量"):
        return hw.classify_local("/trusted/paos", prompt)

    def test_command_input_only_on_stdin_and_fresh_admission(self):
        self.assertEqual(self.classify(), "system")
        self.run.assert_called_once_with(
            ["/trusted/paos", "intent-hex"], input="显示内存用量".encode().hex().encode(),
            cwd="/", env={}, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=3, check=True)
        self.probe.return_value = hw.Hardware("Linux", "x86_64", 1, 65535)
        with self.assertRaises(ValueError):
            self.classify()
        self.probe.side_effect = ValueError("measurement unavailable")
        with self.assertRaises(ValueError):
            self.classify()
        self.assertEqual(self.run.call_count, 1)

    def test_invalid_input_never_dispatched(self):
        for prompt in ("", " ", "中" * 33, "a\x85", "a\n", "\ud800", b"query", None):
            with self.assertRaises(ValueError):
                self.classify(prompt)
        self.run.assert_not_called()
        self.assertEqual(self.classify("中" * 32), "system")

    def test_malformed_replies_and_launch_failures_are_redacted(self):
        for changed in (dict(label="private"), dict(mode="OTHER"), dict(profile="compact"),
                        dict(elapsed_us=True), dict(elapsed_us=2000000), dict(extra=True),
                        dict(estimated_kib=8192.0), dict(budget_kib=1024)):
            self.run.return_value.stdout = json.dumps({**self.data, **changed}).encode() + b"\n"
            with self.assertRaisesRegex(ValueError, "^local classification unavailable$"):
                self.classify()
        raw = json.dumps(self.data).encode()
        for bad in (b"", raw, raw + b"\n\n", raw + b" \n{}\n", b"private" * 100,
                    b'{"label":"private",' + raw[1:] + b"\n"):
            self.run.return_value.stdout = bad
            with self.assertRaisesRegex(ValueError, "^local classification unavailable$"):
                self.classify()
        for exc in (subprocess.TimeoutExpired("private", 3), OSError("private"),
                    subprocess.CalledProcessError(2, "private")):
            self.run.side_effect = exc
            with self.assertRaises(ValueError) as caught:
                self.classify()
            self.assertNotIn("private", str(caught.exception))
            self.assertIsNone(caught.exception.__context__)


if __name__ == "__main__":
    unittest.main()
