"""Unprivileged image checks. No hardware or mounts. / 非特权镜像检查，不访问硬件或挂载。"""

import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from distribution.fabric import image_pack


INIT = Path(__file__).with_name("init.sh")


class GuestModules(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dest = Path(tmp.name)

    def test_assistant_allowlist(self):
        expected = {
            "assistant": "__init__ core frontend guest intelligence keyboard panel peer_core",
            "inference": "__init__ budget fixture hardware provider ratings runtime schedule",
            "fabric": "discovery jobs panel runtime service trust",
        }
        self.assertEqual(set(image_pack.ASSISTANT), set(expected))
        for package, names in expected.items():
            source = INIT.parent.parent / package
            dest = self.dest / package
            image_pack.guest_code(source, dest, image_pack.ASSISTANT[package])
            self.assertEqual(sorted(item.name for item in dest.iterdir()),
                             [name + ".py" for name in names.split()])

    def test_missing_frontend_prevents_build(self):
        for module in image_pack.ASSISTANT["assistant"]:
            if module != "frontend":
                (self.dest / f"{module}.py").write_bytes(b"pass\n")
        with self.assertRaisesRegex(ValueError, "frontend"):
            image_pack.guest_code(self.dest, self.dest / "out", image_pack.ASSISTANT["assistant"])

    @unittest.skipUnless(os.name == "posix", "Unix links")
    def test_no_linked_source_tree(self):
        link = self.dest / "source"
        link.symlink_to(INIT.parent, target_is_directory=True)
        with self.assertRaises(ValueError):
            image_pack.guest_code(link, self.dest / "out", image_pack.ASSISTANT["assistant"])


@unittest.skipUnless(Path("/bin/busybox").is_file(), "Debian PC image builder")
class BootRole(unittest.TestCase):
    def test_temporary_inputs(self):
        source = INIT.read_text(encoding="utf-8")
        checks = source[source.index("fw=/sys/firmware"):source.index("/busybox mount -t tmpfs -o ro,mode=000")]
        checks = (checks.replace("/sys/firmware/qemu_fw_cfg/by_name/opt/paos", "./fw")
                  .replace("/busybox ", "/bin/busybox ").replace("/state/", "./state/"))
        script = """
set -eu
fail() { echo "$1"; exit 1; }
private_file() { [ "$1" = 0600 ] && [ -f "$2" ]; }
""" + checks + '\nprintf "%s %s" "$role" "$address"\n'
        cases = (
            ("desktop", "1", True, 1, "desktop 10.77.0.11"),
            ("server", None, True, 1, "server 10.77.0.12"),
            ("edge", None, True, 1, "edge 10.77.0.13"),
            ("resume", None, False, 1, "resume offline"),
            ("server", "1", True, 1, "cut"),
            ("resume", "1", False, 1, "cut"),
            ("desktop", "1\n", True, 1, "cut"),
            ("desktop\n", None, True, 1, "role"),
            ("desktop", None, True, 16385, "size"),
            ("resume", None, True, 1, "resume-enrollment"),
            ("resume", None, False, 0, "size"),
        )
        for role, cut, peer, size, expected in cases:
            with self.subTest(role=role, cut=cut, size=size, peer=peer), TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "state").mkdir()
                fields = {"role": role, "ca.crt": "x" * size}
                if cut is not None:
                    fields["cut"] = cut
                if peer:
                    fields.update(dict.fromkeys(("peer.key", "peer.crt", "pins.json"), "x"))
                for name, data in fields.items():
                    fw = root / "fw" / name
                    fw.mkdir(parents=True)
                    (fw / "raw").write_text(data, encoding="ascii")
                    (fw / "size").write_text(str(len(data)), encoding="ascii")
                result = subprocess.run(["/bin/busybox", "sh", "-c", script],
                                        text=True, capture_output=True, cwd=root, timeout=5)
                self.assertEqual(result.returncode, 0 if " " in expected else 1, result.stderr)
                self.assertEqual(result.stdout.strip(), expected)
                if not result.returncode:
                    self.assertEqual((root / "state/cut").is_file(), cut is not None)


@unittest.skipUnless(Path("/bin/busybox").is_file(), "Debian PC image builder")
class DiskAdmission(unittest.TestCase):
    """Exercise the actual shell predicates against temporary regular files only.
    用临时普通文件验证启动脚本的准入条件。
    """

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cwd = Path(tmp.name)
        self.disk = self.cwd / "sys/block/vda"
        self.disk.mkdir(parents=True)
        for field, value in (("serial", "paos-assist-60"), ("size", "65536"), ("ro", "0"),
                             ("TYPE", "ext4"), ("LABEL", "PAOSSTATE")):
            (self.disk / field).write_text(value + "\n", encoding="ascii")
        self.root = self.cwd / "persist"
        self.root.mkdir()
        self.root.chmod(0o755)
        (self.root / "lost+found").mkdir()
        self.marker = self.root / "PAOS-ASSIST-60"
        self.marker.write_bytes(b"PAOS-ASSIST-60\n")

    def check(self, expected="", role="desktop"):
        # Extract only the two read-only functions. No init entrypoint, real disks or blkid.
        # 仅提取只读函数，排除初始进程入口、真实磁盘与 blkid。
        source = INIT.read_text(encoding="utf-8")
        checks = source[source.index("check_volume()"):source.index("seal_session()")]
        checks = (checks.replace("/sys/block", "./sys/block").replace("/dev/vda", "./sys/block/vda")
                  .replace("/persist", "./persist").replace("/usr/sbin/blkid", "probe")
                  .replace("/busybox", "/bin/busybox").replace("0:0:755", f"{os.getuid()}:{os.getgid()}:755"))
        script = """
set -eu
fail() { echo "$1"; exit 1; }
probe() { /bin/busybox cat "$6/$3"; }
role=$1
""" + checks + "\ncheck_volume\ncheck_root\n"
        result = subprocess.run(["/bin/busybox", "sh", "-c", script, "test", role],
                                text=True, capture_output=True, cwd=self.cwd, timeout=5)
        self.assertEqual(result.returncode, int(bool(expected)), result.stderr + result.stdout)
        self.assertEqual(result.stdout.strip(), expected)

    def test_disk_and_root(self):
        self.check()
        (self.root / "session").mkdir()
        self.check("reused-disk")
        self.check(role="resume")

    def test_wrong_device_or_format(self):
        for field, error in (("serial", "disk-identity"), ("size", "disk-identity"),
                             ("ro", "disk-identity"), ("TYPE", "disk-format"),
                             ("LABEL", "disk-format")):
            with self.subTest(field=field):
                path = self.disk / field
                value = path.read_bytes()
                path.write_bytes(b"other\n")
                self.check(error)
                path.write_bytes(value)

    def test_extra_disk(self):
        self.disk.with_name("vdb").mkdir()
        self.check("disk-count")

    def test_wrong_marker_or_link(self):
        self.marker.write_bytes(b"PAOS-ASSIST-61\n")
        self.check("disk-marker")
        self.marker.unlink()
        other = self.cwd / "marker"
        other.write_bytes(b"PAOS-ASSIST-60\n")
        self.marker.symlink_to(other)
        self.check("disk-marker")

    def test_hidden_entry_or_writable_root(self):
        (self.root / ".previous").touch()
        self.check("reused-disk")
        self.check("reused-disk", role="resume")
        self.root.chmod(0o777)
        self.check("disk-marker", role="resume")

    def test_recovery_remount_and_kernel_flags(self):
        source = INIT.read_text(encoding="utf-8")
        seal = source[source.index("seal_session()"):source.index("persist()")]
        seal = (seal.replace("/busybox mount", "remount_stub")
                .replace("/busybox awk", "/bin/busybox awk")
                .replace("/proc/mounts", "./mounts"))
        script = """
set -eu
fail() { echo "$1"; exit 1; }
remount_stub() {
    [ "$*" = "-t ext4 -o remount,ro,nosuid,nodev,noexec,noatime /dev/vda /persist" ] &&
        [ "$outcome" = success ]
}
""" + seal + "\nseal_session\n"
        valid = "/dev/vda /persist ext4 ro,nosuid,nodev,noexec,noatime 0 0\n"
        cases = (
            (valid, "success", ""),
            (valid, "error", "remount"),
            (valid + valid, "success", "mount-flags"),
            (valid.replace("ro,", "rw,"), "success", "mount-flags"),
            (valid.replace("ro,", "rw,ro,"), "success", "mount-flags"),
            (valid.replace("noexec,", ""), "success", "mount-flags"),
            (valid.replace("vda", "vdb"), "success", "mount-flags"),
            (valid.replace("ext4", "tmpfs"), "success", "mount-flags"),
            ("", "success", "mount-flags"),
        )
        for record, outcome, expected in cases:
            with self.subTest(record=record, outcome=outcome):
                (self.cwd / "mounts").write_text(record, encoding="ascii")
                result = subprocess.run(["/bin/busybox", "sh", "-c", script], cwd=self.cwd,
                                        env={"outcome": outcome}, text=True, capture_output=True, timeout=5)
                self.assertEqual(result.returncode, int(bool(expected)), result.stderr + result.stdout)
                self.assertEqual(result.stdout.strip(), expected)


if __name__ == "__main__":
    unittest.main()
