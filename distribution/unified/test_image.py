"""Exercise PID 1 admission with ordinary files only. / 仅用普通文件验证初始进程准入。"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
INIT = (HERE / "init.sh").read_text(encoding="utf-8")
BUILD = (HERE.parent / "pc/build.sh").read_text(encoding="utf-8")


class Image(unittest.TestCase):
    def test_boundaries(self):
        self.assertEqual(INIT.count("fw_cfg"), 1)
        self.assertIn('[ "$module" != /drivers/qemu_fw_cfg.ko ] || continue', INIT)
        for value in ("/dev/sd", "/dev/nvme", "swapon", "mkfs", "dhcp"):
            self.assertNotIn(value, INIT)
        self.assertIn("read -r role < /role", INIT)
        self.assertLess(INIT.index("exec /standalone-init"), INIT.index("for list in /durable-load"))
        self.assertLess(INIT.index("mount_flags ro"), INIT.index("mount_flags rw"))
        self.assertLess(INIT.index("\npersist\n"), INIT.index("ip link set lo up"))
        self.assertIn("ro,noload,nosuid,nodev,noexec", INIT)
        self.assertIn("--reuid=1101 --regid=1101 --clear-groups --bounding-set=-all", INIT)
        self.assertIn('--no-new-privs /usr/bin/python3 -EsBu -m distribution.unified.guest "$role"', INIT)
        self.assertIn("drivers=(virtio_blk crc32c_generic ext4 virtio_net virtio_rng)", BUILD)

    @unittest.skipUnless(Path("/bin/bash").is_file(), "Linux PC image builder")
    def test_entry_point(self):
        with tempfile.TemporaryDirectory() as tmp:
            for args in ([], [tmp, "/fake", "server"], [tmp, "/fake", "full", "edge"]):
                result = subprocess.run(["/bin/bash", HERE / "image.sh", *args],
                                        cwd=tmp, timeout=5, capture_output=True)
                self.assertEqual(result.returncode, 2)
            self.assertFalse(list(Path(tmp).iterdir()))


@unittest.skipUnless(Path("/bin/busybox").is_file(), "Debian PC image builder")
class Admission(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.disk = self.root / "persist"
        self.disk.mkdir()
        self.disk.chmod(0o755)
        self.seed = self.disk / "PAOS-ASSIST-60"
        self.seed.write_bytes(b"PAOS-ASSIST-60\n")
        self.seed.chmod(0o644)
        self.enroll = self.disk / "enroll"
        self.users = self.disk / "users"
        self.state = self.root / "state"
        for directory in (self.enroll, self.users, self.state):
            directory.mkdir(mode=0o700)
        for name in ("role", "ca.crt", "peer.crt", "peer.key", "pins.json"):
            field = self.enroll / name
            field.write_bytes(b"desktop\n" if name == "role" else b"fixture")
            field.chmod(0o600)

    def shell(self, script, expected):
        head = 'set -eu\numask 077\nfail() { echo "$1"; exit 0; }\n'
        run = subprocess.run(["/bin/busybox", "sh", "-c", head + script.replace("/busybox ", "/bin/busybox ")],
                             cwd=self.root, timeout=5, capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout.strip(), expected)

    def test_selection(self):
        source = INIT[INIT.index("select_mode()"):INIT.index("check_volume()")].replace("/sys/", "./sys/")
        for role, expected in (("desktop", "no"), ("edge", "disk-count")):
            self.shell(source + f'\nrole={role}\ndurable=no\nselect_mode\necho "$durable"', expected)
        path = self.root / "sys/bus/virtio/devices"
        for i, value, expected in ((0, "0x0001", "no"), (1, "0x0002", "yes"), (2, "0x0002", "disk-count")):
            entry = path / f"virtio{i}"
            entry.mkdir(parents=True)
            (entry / "device").write_text(value + "\n")
            self.shell(source + '\nrole=desktop\ndurable=no\nselect_mode\necho "$durable"', expected)

    def test_volume(self):
        path = self.root / "sys/block/vda"
        path.mkdir(parents=True)
        source = INIT[INIT.index("check_volume()"):INIT.index("check_session()")]
        source = source.replace("/sys/block", "./sys/block").replace("/dev/vda", "./sys/block/vda")
        source = source.replace("/usr/sbin/blkid", "probe")
        script = 'probe() { /busybox cat "$6/$3"; }\n' + source + '\ncheck_volume\necho ok'
        fields = dict(serial="paos-assist-60", size="65536", ro="0", TYPE="ext4", LABEL="PAOSSTATE")
        for key, value in fields.items():
            (path / key).write_text(value)
        self.shell(script, "ok")
        for key, value in fields.items():
            (path / key).write_text("wrong")
            self.shell(script, "disk-format" if key.isupper() else "disk-identity")
            (path / key).write_text(value)
        (path.parent / "vdb").mkdir()
        self.shell(script, "disk-count")

    def check(self, expected, *, role="desktop", replay=":"):
        # Retain the real marker and file checks. Replace owners, devices and mounts.
        # 保留标记和文件验证，仅替换属主、设备和挂载操作。
        uid = f"{os.getuid()}:{os.getgid()}"
        source = INIT[INIT.index("check_session()"):INIT.index("mount_flags()")]
        source += INIT[INIT.index("persist()"):INIT.index("# PID 1 entry")]
        source = (source.replace("/persist", "./persist").replace("/state/", "./state/")
                  .replace("/busybox mount ", ": ").replace("/busybox umount ", ": ")
                  .replace("/busybox chown 1101:1101", ":").replace("/busybox chown 0:0", ":")
                  .replace("/busybox sync", ":").replace("= 1101:1101:", f"= {uid}:")
                  .replace("= 0:0:", f"= {uid}:"))
        stub = f"""
role={role}
wait_device() {{ :; }}
check_volume() {{ :; }}
private_file() {{ /busybox chmod "$1" "$2"; }}
mount_flags() {{ if [ "$1" = rw ]; then {replay}; fi; }}
"""
        self.shell(stub + source + '\npersist\necho "fresh=$RESIDENT_FRESH"', expected)

    def test_consume_and_reopen(self):
        self.check("fresh=1")
        self.assertEqual((self.disk / ".resident-role").read_bytes(), b"desktop\n")
        self.assertEqual((self.state / "peer.key").read_bytes(), b"fixture")
        self.assertFalse((self.state / "role").exists())
        self.assertFalse(self.seed.exists())
        self.check("fresh=0")
        self.check("role-binding", role="edge")
        (self.disk / ".resident-role").unlink()
        (self.disk / "session").rmdir()
        self.check("incomplete-session")

    def test_enrollment_files(self):
        key = self.enroll / "peer.key"
        key.chmod(0o644)
        self.check("enrollment")
        key.chmod(0o600)
        for size in (0, 8193):
            key.write_bytes(bytes(size))
            self.check("size")
        key.write_bytes(b"fixture")
        alias = self.root / "alias"
        alias.hardlink_to(key)
        self.check("enrollment")
        key.unlink()
        key.symlink_to(alias)
        self.check("enrollment")
        (self.enroll / ".extra").touch()
        self.check("enrollment-field")
        self.assertTrue(self.seed.exists())

    def test_replay_and_roles(self):
        self.check("changed-enrollment", replay="echo replacement > persist/enroll/peer.key")
        self.assertTrue(self.seed.exists())
        (self.enroll / "role").write_bytes(b"edge")
        self.check("role-binding", role="edge")
        (self.enroll / "role").write_bytes(b"edge\n")
        self.check("fresh=1", role="edge")
        (self.users / "reports.json").touch()
        self.check("users", role="edge")

    def test_directory_guards(self):
        self.users.chmod(0o755)
        self.check("users")
        self.users.chmod(0o700)
        (self.users / ".old").touch()
        self.check("users")
        self.enroll.chmod(0o750)
        self.check("enrollment")
        self.assertTrue(self.seed.exists())
