"""Check resident PID 1 against ordinary fixtures, with no mounts or devices.
只用普通文件替身验证常驻初始进程条件，不执行挂载或设备操作。
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from distribution.fabric import image_pack


HERE = Path(__file__).resolve().parent
INIT = (HERE / "init.sh").read_text(encoding="utf-8")
BUILD = (HERE.parent / "pc/build.sh").read_text(encoding="utf-8")
MODULES = ("__init__", "guest", "core", "network", "assistant", "panel", "indicator", "identity")


class Image(unittest.TestCase):
    def test_explicit_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "modules"
            image_pack.guest_code(HERE, dest, MODULES)
            self.assertEqual({path.stem for path in dest.iterdir()}, set(MODULES))
            pack = BUILD[BUILD.index("image_pack.guest_code(resident,"):]
            self.assertIn(", ".join(f'"{name}"' for name in MODULES), pack.split("PY\n", 1)[0])
            self.assertIn('"_multiprocessing", "_posixshmem"', BUILD)
            self.assertIn('distribution.resident.panel "$root/$target"', BUILD)

    def test_runtime_boundary(self):
        self.assertIn('--reuid=1101 --regid=1101 --clear-groups --bounding-set=-all', INIT)
        self.assertIn('--no-new-privs /usr/bin/python3 -EsBu -m distribution.resident.guest "$role"', INIT)
        self.assertIn("esac\npersist\n", INIT)
        self.assertLess(INIT.index("mount_flags ro"), INIT.index("mount_flags rw"))
        self.assertIn("ro,noload,nosuid,nodev,noexec", INIT)
        self.assertNotIn("mkfs", INIT)


@unittest.skipUnless(Path("/bin/busybox").is_file(), "Debian PC image builder")
class Admission(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.mounted = self.work / "persist"
        self.mounted.mkdir(mode=0o755)
        self.mounted.chmod(0o755)
        self.marker = self.mounted / "PAOS-ASSIST-60"
        self.marker.write_bytes(b"PAOS-ASSIST-60\n")
        self.marker.chmod(0o644)
        self.used = self.mounted / "PAOS-RESIDENT-90"
        self.binding = self.mounted / ".resident-role"
        self.session = self.mounted / "session"

    def shell(self, script, expected="", error=False):
        run = subprocess.run(["/bin/busybox", "sh", "-c",
                              'set -eu\nfail() { echo "$1"; exit 1; }\n' +
                              script.replace("/busybox ", "/bin/busybox ")],
                             cwd=self.work, timeout=4, capture_output=True, text=True)
        self.assertEqual(run.returncode, int(error), run.stderr + run.stdout)
        self.assertEqual(run.stdout.strip(), expected)

    def test_disk_identity(self):
        volume = self.work / "sys/block/vda"
        volume.mkdir(parents=True)
        guard = INIT[INIT.index("check_volume()"):INIT.index("check_session()")]
        guard = guard.replace("/sys/block", "./sys/block").replace("/dev/vda", "./sys/block/vda")
        guard = guard.replace("/usr/sbin/blkid", "probe")
        script = 'probe() { /busybox cat "$6/$3"; }\n' + guard + "\ncheck_volume"
        fields = dict(serial="paos-assist-60", size="65536", ro="0", TYPE="ext4", LABEL="PAOSSTATE")
        for name, value in fields.items():
            (volume / name).write_text(value + "\n")
        self.shell(script)
        for name, value in fields.items():
            with self.subTest(field=name):
                (volume / name).write_text("unknown\n")
                self.shell(script, "disk-format" if name.isupper() else "disk-identity", True)
                (volume / name).write_text(value + "\n")
        volume.with_name("vdb").mkdir()
        self.shell(script, "disk-count", True)

    def test_roles_and_enrollment(self):
        fw = self.work / "fw"
        (self.work / "state").mkdir()
        guard = INIT[INIT.index("fw=/sys/firmware"):INIT.index("/busybox mount -t tmpfs -o ro,mode=000")]
        guard = guard.replace("/sys/firmware/qemu_fw_cfg/by_name/opt/paos", "./fw")
        guard = guard.replace("/state/", "./state/")
        script = ('private_file() { [ "$1" = 0600 ] && [ -f "$2" ]; }\n' + guard +
                  '\necho "$role $address"')
        for role, size, expected in (("desktop", 8192, "desktop 10.77.0.11"),
                                     ("edge", 1, "edge 10.77.0.13"),
                                     ("resume", 1, "role"), ("server", 1, "role"),
                                     ("edge\n", 1, "role"), ("desktop", 8193, "size"),
                                     ("edge", 0, "size")):
            with self.subTest(role=role, size=size):
                for name in ("role", "ca.crt", "peer.crt", "peer.key", "pins.json"):
                    field = fw / name
                    field.mkdir(parents=True, exist_ok=True)
                    data = role if name == "role" else "x" * size
                    (field / "raw").write_text(data)
                    (field / "size").write_text(str(len(data)))
                self.shell(script, expected, " " not in expected)
        (fw / "cut").mkdir()
        self.shell(script, "enrollment-field", True)
        (fw / "cut").rmdir()
        (fw / "ca.crt/size").write_text("2")
        self.shell(script, "enrollment", True)

    def check(self, expected, role="desktop", *, replay=None):
        # Retain real path/ownership predicates. Only the device and mount actions are stubs.
        # 保留真实路径与属主判断，仅替代设备和挂载动作。
        owner = f"{os.getuid()}:{os.getgid()}"
        script = INIT[INIT.index("check_session()"):INIT.index("mount_flags()")]
        script = script.replace("0:0:755", owner + ":755").replace("0:0:600", owner + ":600")
        script = script.replace("1101:1101:700", owner + ":700")
        script = script.replace("0:0:644", owner + ":644")
        script += INIT[INIT.index("persist()"):INIT.index("# PID 1")]
        script = (script.replace("/persist", "./persist").replace("/busybox mount ", "mount_stub ")
                  .replace("/busybox umount ", ": ").replace("/busybox sync", ":")
                  .replace("/busybox chown 1101:1101", ":").replace("/busybox chown 0:0", ":"))
        script = f"""
umask 077
role={role}
wait_device() {{ :; }}
check_volume() {{ :; }}
mount_stub() {{ :; }}
mount_flags() {{ {replay or ':'}; }}
""" + script + '\npersist\necho "fresh=$RESIDENT_FRESH"'
        self.shell(script, expected, not expected.startswith("fresh="))

    def test_initialization_recovery_and_role_swap(self):
        self.check("fresh=1")
        self.assertEqual(self.binding.read_bytes(), b"desktop\n")
        self.assertEqual(list(self.session.iterdir()), [])
        self.check("fresh=0")
        self.check("role-binding", "edge")
        (self.session / "core.db").write_bytes(b"preserved")
        self.check("fresh=0")
        self.assertEqual((self.session / "core.db").read_bytes(), b"preserved")

    def test_unsafe_session(self):
        self.check("fresh=1", "edge")
        self.session.chmod(0o750)
        self.check("session", "edge")
        self.session.rmdir()
        self.check("incomplete-session", "edge")
        self.session.symlink_to(self.work)
        self.check("session", "edge")

    def test_consumed_seed_rejects_dual_or_lost_layout(self):
        self.check("fresh=1")
        self.assertTrue(self.used.is_file())
        self.assertFalse(self.marker.exists())
        self.marker.write_bytes(self.used.read_bytes())
        self.check("disk-marker")
        self.marker.unlink()
        self.session.rmdir()
        self.binding.unlink()
        self.check("incomplete-session")
        self.assertFalse(self.session.exists())

    def test_no_reinitialize_after_replay(self):
        self.check("fresh=1")
        self.check("changed-session", replay='if [ "$1" = rw ]; then mv persist/session ./aside; '
                   'mv persist/.resident-role ./marker; '
                   'mv persist/PAOS-RESIDENT-90 persist/PAOS-ASSIST-60; fi')
        self.assertFalse(self.session.exists())

    def test_unexpected_root_and_links(self):
        hidden = self.mounted / ".unexpected"
        hidden.touch()
        self.check("reused-disk")
        hidden.unlink()
        self.check("fresh=1")
        self.binding.chmod(0o644)
        self.check("role-binding")
        self.binding.chmod(0o600)
        (self.work / "alias").hardlink_to(self.binding)
        self.check("role-binding")
        self.binding.unlink()
        self.check("incomplete-session")
        self.binding.symlink_to(self.work / "alias")
        self.check("role-binding")

    def test_mount_flags(self):
        check = INIT[INIT.index("mount_flags()"):INIT.index("persist()")]
        check = check.replace("/proc/mounts", "./mounts")
        record = "/dev/vda /persist ext4 rw,nosuid,nodev,noexec 0 0\n"
        for flags, mode, ok in ((record, "rw", True), (record.replace("rw,", "ro,"), "ro", True),
                                (record, "ro", False), (record * 2, "rw", False),
                                (record.replace("vda", "vdb"), "rw", False),
                                (record.replace("rw,", "rw,ro,"), "rw", False),
                                (record.replace(",nodev", ""), "rw", False),
                                (record.replace(",noexec", ""), "rw", False)):
            with self.subTest(flags=flags, mode=mode):
                (self.work / "mounts").write_text(flags)
                self.shell(check + "\nmount_flags " + mode, "" if ok else "mount-flags", not ok)


if __name__ == "__main__":
    unittest.main()
