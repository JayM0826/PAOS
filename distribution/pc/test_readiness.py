"""Offline record checks only. Synthetic data is never booted. / 仅用合成记录，不启动设备。"""

from base64 import b64decode
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

if __package__:
    from . import readiness as r
else:
    import readiness as r


IMAGE = "paos-live-x86_64.img"
COMMIT = "c" * 40
KERNEL = "vmlinuz-6.12.0-amd64"
TARGET = "q35-x86_64-tcg"
PNG = b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8A"
                "AQUBAScY42YAAAAASUVORK5CYII=")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def manifest(table):
    return "".join(f"{value}  {name}\n" for name, value in table.items()).encode()


def encode(record):
    return json.dumps(record).encode()


HERE = Path(__file__).resolve().parent


def evidence(image, *, gui=(HERE / "ui.c").is_file(), query=(HERE / "query.c").is_file()):
    mode = "PC GUI" if gui else "PC TEXT"
    firmware, variables, kernel = sha(b"code"), sha(b"vars"), sha(b"kernel")
    components = {"./" + s: sha(s.encode()) for s in ("bin/paos", "bin/guest", "busybox", "init", "load")}
    components["./drivers/usb-storage.ko"] = sha(b"usb")
    inputs = {KERNEL: kernel, "paos": components["./bin/paos"], "busybox": components["./busybox"],
              "distribution/pc/init.sh": components["./init"], "usb/storage/usb-storage.ko": sha(b"usb")}
    smoke = {"/usr/share/OVMF/OVMF_CODE_4M.fd": firmware, "/usr/share/OVMF/OVMF_VARS_4M.fd": variables,
             "/boot/" + KERNEL: kernel, "/inputs/paos": inputs["paos"]}
    aux = {"manifest.txt": (b"kernel=6.12.0-amd64\nepoch=1740000000\n"
                            b"drivers=xhci_pci hid_generic usbhid sd_mod usb_storage bochs ahci\n"),
           "drivers.txt": (b"usb/storage/usb-storage.ko\nbuiltin xhci_pci\nbuiltin hid_generic\n"
                           b"builtin usbhid\nbuiltin sd_mod\nbuiltin bochs\nbuiltin ahci\n"),
           "components.sha256": manifest(components),
           "inputs.sha256": manifest(inputs)}
    sums = {"esp/" + name: sha(name.encode()) for name in r.disk.FILES}
    sums.update({name: sha(data) for name, data in aux.items()})
    sums.update({IMAGE: image, "esp/boot/vmlinuz": kernel})
    first = dict(id=1, ms=12, total=777, available=120)
    refresh = dict(first, id=2, ms=25, available=118)
    boot = dict(usb_bytes_read=1024, firmware_sha256=firmware, initial_vars_sha256=variables,
                image_sha256=image, display=mode, shutdown="guest-shutdown",
                samples=[first, first, refresh], physical="not_run")
    rescue = dict(target=TARGET, boot="direct-kernel-busybox-initramfs", kernel_sha256=kernel,
                  initrd_sha256=sha(b"rescue"), attached_disks=0, marker="PC RESCUE x86_64 RAM OK",
                  exit_code=0, physical_activation="blocked", physical_hardware="not_run")
    protected = dict(target=TARGET, image_sha256=image, observation_seconds=10,
                     internal=dict(before_sha256=r.INTERNAL, after_sha256=r.INTERNAL,
                                   write_requests=0, write_bytes=0, discard_requests=0),
                     firmware=dict(initial_order=[], ready_order=[1, 0], shutdown_order=[1, 0],
                                   ready_entries_sha256=sha(b"entries"), shutdown_entries_sha256=sha(b"entries")),
                     guest=dict(mounted_block_devices=0, swap_devices=0, state="tmpfs", first_sample_id=1,
                                refreshed_sample_id=2, text_recovery=True, controlled_shutdown=True),
                     media=dict(missing="firmware_only", damaged="firmware_only"),
                     physical_activation="blocked", physical_hardware="not_run")
    frame = (mode + "\n").encode()
    first = b"PC READ count=1 source=/proc/meminfo\n" if query else b""
    second = b"PC READ count=2 source=/proc/meminfo\n" if query else b""
    start = (b"PC EFI RAM 65536 uid=1101\nPC STORAGE BEGIN mounts=0 swap=0 state=tmpfs\nPC READY\n"
             + frame + b"PC HOME\n" + first + frame)
    a = b"PC DEVICE id=1 ms=12 total=777 available=120\n"
    b = b"PC DEVICE id=2 ms=25 total=777 available=118\n"
    tasks = b"PC TASKS ms=15 pid=5 count=20\n" if gui else b"PC TASKS\n"
    services = b"PC SERVICES ms=17 pid=5 init=1 model=1\n" if gui else b"PC SERVICES\n"
    navigation = frame + tasks + frame + services + frame
    read = second + frame
    end = b"PC STOP\nPC STORAGE END mounts=0 swap=0 state=tmpfs\n"
    files = {
        "source.txt": f"commit={COMMIT}\nsource_date_epoch=1740000000\n".encode(),
        "result.txt": b"exit_code=0\nphysical_hardware=not_run\n",
        "smoke/boot-inputs.sha256": manifest(smoke),
        "rebuild.sha256": manifest({"first/" + IMAGE: image, "second/" + IMAGE: image}),
        "evidence/boot.json": encode(boot), "evidence/rescue.json": encode(rescue),
        "evidence/protection.json": encode(protected),
        "evidence/main-serial.log": start + a + navigation + a + read + b + frame + b"PC HOME\n" + end,
        "evidence/protected-serial.log": start + a + read + b + b"PC TEXT\n" + b + end,
    }
    for stage in ("first/", "second/"):
        files[stage + "image.sha256"] = manifest(sums)
        files.update({stage + name: data for name, data in aux.items()})
    for page in ("home", "device", "tasks", "services", "return", "refresh", "back"):
        files["evidence/" + page + ".png"] = PNG
    return files


def write(root, image, records):
    table = {"./" + IMAGE: image}
    for name, data in records.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        table["./" + name] = sha(data)
    (root / "SHA256SUMS").write_bytes(manifest(table))


class Packet(unittest.TestCase):
    def cli(self, expected_exit, *args):
        process = subprocess.run([sys.executable, "-B", r.__file__, *args],
                                 capture_output=True, timeout=30)
        self.assertEqual(process.returncode, expected_exit, process.stderr)
        self.assertEqual(process.stderr, b"")
        self.assertNotIn(b"private", process.stdout)
        packet = json.loads(process.stdout)
        self.assertIs(packet["activation_allowed"], False)
        self.assertEqual((packet["physical"], packet["physical_evidence"]), ("blocked", "not_run"))
        return packet

    def test_no_activation_or_missing_identity(self):
        packet = self.cli(1)
        self.assertEqual(packet["packet"], "incomplete")
        self.assertIn("model", packet["missing_physical"])
        self.assertIn("owner_authorization", packet["missing_physical"])
        for args in (("--activate", "private"), ("private",), ("--commit", COMMIT)):
            self.assertEqual(self.cli(1, *args)["packet"], "rejected")

    def test_navigation_by_stage_and_clean_shutdown(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for gui, query in ((False, False), (True, False), (True, True)):
                if gui:
                    (root / "ui.c").touch()
                if query:
                    (root / "query.c").touch()
                records = evidence(sha(b"fixture"), gui=gui, query=query)
                log = records["evidence/main-serial.log"].decode().splitlines()
                boot = json.loads(records["evidence/boot.json"])
                with self.subTest(gui=gui, query=query), patch.object(r.protection, "HERE", root):
                    r.check_console(log, boot)
                    protected = records["evidence/protected-serial.log"].decode().splitlines()
                    self.assertEqual(r.protection.session(protected),
                                     json.loads(records["evidence/protection.json"])["guest"])
                    for bad in ("PC INIT FAILED state", "PC STALE", "PC GUEST RETRY",
                                r.protection.BEGIN, r.protection.END, "PC READY", "PC STOP"):
                        with self.assertRaises(ValueError):
                            r.check_console(log[:-2] + [bad] + log[-2:], boot)
                    for prefix in ("PC TASKS", "PC SERVICES", "PC DEVICE", "PC HOME"):
                        with self.assertRaises(ValueError):
                            r.check_console([s for s in log if not s.startswith(prefix)], boot)
                    wrong = evidence(sha(b"fixture"), gui=gui, query=not query)
                    with self.assertRaises(ValueError):
                        r.check_console(wrong["evidence/main-serial.log"].decode().splitlines(), boot)

    def test_consistency_only_and_immutable_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            # A blank partition, valid GPT and synthetic receipts. Never a boot test.
            # 仅检验记录关联，分区内没有真实操作系统。
            with (root / IMAGE).open("w+b") as f:
                f.truncate(r.disk.SECTORS * r.disk.SECTOR)
                for sector, block in r.disk.metadata():
                    f.seek(sector * r.disk.SECTOR)
                    f.write(block)
                f.seek(0)
                image = hashlib.file_digest(f, "sha256").hexdigest()
            write(root, image, evidence(image))
            args = (root, "--commit", COMMIT, "--image-sha256", image)
            before = {p: p.stat().st_mtime_ns for p in root.rglob("*")}
            packet = self.cli(0, *args)
            self.assertEqual(packet["packet"], "emulation_records_matched")
            self.assertEqual(packet["model_measurement"], "not_run")
            self.assertEqual(packet["rating_replay"], "offline_fixture_only")
            self.assertEqual(before, {p: p.stat().st_mtime_ns for p in root.rglob("*")})
            self.assertEqual(self.cli(1, *args[:-1], "e" * 64)["packet"], "rejected")
            (root / "first/components.sha256").write_bytes(b"private")
            self.assertEqual(self.cli(1, *args)["packet"], "rejected")

    def test_missing_evidence_and_rehashed_claims(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            image = sha(b"pretend")
            records = evidence(image)
            write(root, image, records)
            # No disk needed. Any incomplete input must fail before image access.
            # 证据不足时必须在读取镜像前关闭。
            with patch.object(r.Archive, "image", side_effect=AssertionError):
                for name, value in records.items():
                    with self.subTest(missing=name):
                        (root / name).unlink()
                        with self.assertRaises(OSError):
                            r.review(root, COMMIT, image)
                        (root / name).write_bytes(value)
                with self.assertRaises(ValueError):
                    r.review(root, "d" * 40, image)
                for name, old, new in (
                        ("smoke/boot-inputs.sha256", sha(b"code"), sha(b"fake")),
                        ("evidence/boot.json", '"ms": 25', '"ms": 12'),
                        ("evidence/boot.json", '"available": 118', '"available": 888'),
                        ("evidence/boot.json", '"usb_bytes_read": 1024', '"usb_bytes_read": true'),
                        ("evidence/main-serial.log", "PC READY", "PC OTHER"),
                        ("evidence/main-serial.log", "PC STOP", "PC GUEST RETRY\nPC STOP"),
                        ("evidence/main-serial.log", "PC STOP", r.protection.BEGIN + "\nPC STOP"),
                        ("evidence/main-serial.log", "PC STOP", "PC STALE\nPC STOP"),
                        ("evidence/protected-serial.log", "PC TEXT", "PC GUI"),
                        ("evidence/rescue.json", '"attached_disks": 0', '"attached_disks": 1'),
                        ("evidence/rescue.json", sha(b"kernel"), sha(b"unknown")),
                        ("evidence/protection.json", '"write_bytes": 0', '"write_bytes": false'),
                        ("evidence/protection.json", '"write_requests": 0', '"write_requests": 1'),
                        ("evidence/protection.json", '"discard_requests": 0', '"discard_requests": 1'),
                        ("evidence/protection.json", r.INTERNAL, sha(b"changed")),
                        ("evidence/protection.json", '"shutdown_order": [1, 0]', '"shutdown_order": [0, 1]'),
                        ("evidence/protection.json", '"observation_seconds": 10', '"observation_seconds": 1'),
                        ("evidence/protection.json", "firmware_only", "fallback"),
                        ("evidence/protection.json", '"physical_activation": "blocked"', '"activation": true')):
                    with self.subTest(claim=old):
                        self.assertIn(old.encode(), records[name])
                        write(root, image, {**records, name: records[name].replace(old.encode(), new.encode())})
                        with self.assertRaises(ValueError):
                            r.review(root, COMMIT, image)

    def test_no_ambiguous_records_or_linked_input(self):
        with self.assertRaises(ValueError):
            r.load(b'{"guest":{"key":1,"key":1}}')
        with self.assertRaises(ValueError):
            r.checksums(manifest({"a": "a" * 64}) * 2)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            manifest_path = root / "SHA256SUMS"
            manifest_path.write_bytes(manifest({"ok": "a" * 64}))
            with self.assertRaises(ValueError):
                r.Archive(root / ".." / root.name)
            os.link(manifest_path, root / "duplicate")
            with self.assertRaises(ValueError):
                r.Archive(root)

    def test_rating_regression_blocks_review(self):
        with patch.object(r, "same", side_effect=ValueError):
            with self.assertRaises(ValueError):
                r.rating_fixture()


if __name__ == "__main__":
    unittest.main()
