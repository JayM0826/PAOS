"""Synthetic CI records only. / 只构造测试文件，不启动系统或访问设备。"""
from functools import lru_cache
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

try:
    from PIL import Image
except ImportError:
    Image = None

if __package__:
    from . import candidate as c, test_readiness as fixture
else:
    import candidate as c
    import test_readiness as fixture


@lru_cache(maxsize=24)
def png(tag, sample=0, gui=True, system=False):
    frame = Image.new("RGB", (800, 600))
    if gui:
        frame.paste((0, 223, 193), (40, 96, 740, 124))
    x = 28 * tag
    frame.paste("white", (x, 150, x + 24, 200))
    if sample:
        x = 60 * sample
        frame.paste("white", (x, 275, x + 48, 320))
    if system and gui:
        for x, y, width in ((64, 306, 18), (424, 306, 18), (64, 411, 18), (424, 411, 90)):
            frame.paste("white", (x, y - 25, x + width, y))
    if system and not gui:
        for y in (10, 30, 50):
            frame.paste("white", (0, y, 180, y + 8))
    out = BytesIO()
    frame.save(out, format="PNG")
    return out.getvalue()


def records(image):
    files = fixture.evidence(image, gui=True, query=True)
    files.update({name: b"fixture" for name in c.EXTRA})
    files["boot.log"] = (
        f"PAOS_LIVE_IMAGE_SHA256={image}\n"
        "PASS PC Live QEMU UEFI removable USB, keyboard, display, refresh and guest poweroff\n"
        f"PASS PC NO UART UEFI USB image_sha256={image} usb_bytes_read=2048 "
        "home device refresh home guest-shutdown\n"
        "PASS PC SYSTEM UEFI USB 4rltq English Chinese text guest-shutdown\n"
    ).encode("ascii")
    files.update({name: b"" for name in (*c.EMPTY, "first.log")})
    files["smoke/intent-manifest.json"] = fixture.encode(
        dict(service="paos.local.intent", standard="status-v1", local_only=True, charge=0))
    docker = "distribution/pc/Dockerfile"
    font = "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"
    digest = fixture.sha(b"fixture")
    files["inputs.sha256"] = fixture.manifest({name: digest for name in (
        "target/debug/paos", "Cargo.lock", "rust-toolchain.toml", "distribution/pc/ci.sh", docker)})
    files["smoke/boot-inputs.sha256"] += fixture.manifest({font: digest})
    for stage in ("first/", "second/"):
        files[stage + "inputs.sha256"] += fixture.manifest({name: digest for name in (
            docker, font, "container-build-lock.txt", "distribution/pc/ui.c", "distribution/pc/query.c",
            "distribution/pc/system_status.h")})
        sums = c.r.checksums(files[stage + "image.sha256"])
        sums["inputs.sha256"] = fixture.sha(files[stage + "inputs.sha256"])
        files[stage + "image.sha256"] = fixture.manifest(sums)

    boot = json.loads(files["evidence/boot.json"])
    first, _, second = boot["samples"]
    result, fresh, last = (dict(second, id=i, ms=i * 12) for i in (3, 4, 5))
    receipts = [c.question.receipt(*row) for row in ((1, "suggest", 0, "system"),
                (1, "cancel", 0, "operator"), (2, "suggest", 0, "system"), (2, "allow", 1, "confirmed"))]
    device = "PC DEVICE id={id} ms={ms} total={total} available={available}"
    gui, text, home = "PC GUI", "PC TEXT", "PC HOME"
    start = files["evidence/main-serial.log"].decode().splitlines()
    end = start[-2:]
    main = start[:-2] + [
        receipts[0], "PC SUGGEST", gui, "PC CONFIRM", receipts[1], "PC CANCEL", gui, home,
        receipts[2], "PC SUGGEST", gui, "PC CONFIRM", receipts[3], c.question.read_mark(3), gui,
        device.format(**result).replace("DEVICE", "RESULT"), gui, device.format(**result),
        c.question.read_mark(4), gui, device.format(**fresh), gui, home, gui, home, gui, home,
        gui, "PC TASKS ms=52 pid=5 count=17", gui, "PC SERVICES ms=56 pid=5 init=1 model=1",
        gui, device.format(**fresh), c.question.read_mark(5), gui, device.format(**last),
        text, device.format(**last), text, "PC TASKS", text, home, *end]
    files["evidence/main-serial.log"] = ("\n".join(main) + "\n").encode()
    crash = start[:6] + ["PC TEST RENDER SIGBUS", "PC TEST REAP SIGBUS", text, device.format(**first),
                        text, device.format(**first), text, "PC TASKS", text, home, *end]
    files["evidence/crash-serial.log"] = ("\n".join(crash) + "\n").encode()
    files["evidence/state-lab.json"] = fixture.encode(dict(
        scope="isolated-emulation", boot="direct-kernel", kernel_sha256=fixture.sha(b"kernel"),
        initrd_sha256=fixture.sha(b"state lab"), disk_bytes=67108864, filesystem="FAT32",
        boots=["PAOS STATE COMMITTED 1 1 1", "PAOS STATE REPLAY 1 1 1 REVOKED"],
        exit_codes=[0, 0], physical="not_run"))
    files["evidence/crash.json"] = fixture.encode(dict(
        usb_bytes_read=512, firmware_sha256=boot["firmware_sha256"], initial_vars_sha256=boot["initial_vars_sha256"],
        image_sha256=image, probe_image_sha256=fixture.sha(b"probe"), sample=first, fault="SIGBUS",
        signal_observed=True, automatic_text=True, keys="1120q", shutdown="guest-shutdown", physical="not_run"))
    files["evidence/visual.json"] = fixture.encode(dict(
        resolution=[800, 600], languages=["en", "zh"], console_pid=5, tasks=17, model_present=True,
        previous=fresh, refreshed=last, text_navigation=True, physical="not_run"))
    for name, value in {
        "home": png(1), "device": png(2, 1), "tasks": png(3), "services": png(4),
        "return": png(2, 1), "refresh": png(2, 2), "back": png(1), "query-first": png(5, 2),
        "query-confirm": png(5, 2), "query-cancel": png(1), "query-result": png(6, 3),
        "query-manual": png(2, 3), "query-refresh": png(2, 4), "visual-home": png(1),
        "visual-home-en": png(1), "visual-home-zh": png(7), "visual-tasks": png(3),
        "visual-services": png(4), "visual-device": png(2, 4), "visual-refresh": png(2, 5),
        "visual-text": png(9, gui=False), "visual-text-tasks": png(10, gui=False),
        "visual-text-home": png(11, gui=False), "protected-device": png(2, 2),
        "protected-text": png(9, gui=False), "missing-firmware": png(12), "damaged-firmware": png(13),
        "crash-home": png(1), "crash-device": png(9, gui=False), "crash-text-tasks": png(10, gui=False),
        "crash-text-home": png(11, gui=False), "system-en": png(14, system=True),
        "system-zh": png(15, system=True), "system-text": png(16, gui=False, system=True)
    }.items():
        files[f"evidence/{name}.png"] = value
    files["evidence/system.json"] = fixture.encode(dict(
        usb_bytes_read=512, firmware_sha256=boot["firmware_sha256"], initial_vars_sha256=boot["initial_vars_sha256"],
        image_sha256=image, keys="4rltq", resolution=[800, 600], languages=["en", "zh"],
        screens_sha256={name: fixture.sha(files["evidence/" + name]) for name in
                        ("system-en.png", "system-zh.png", "system-text.png")},
        samples=[dict(ms=ms, interfaces=0, mounts=0, swaps=0, state_kib=65536) for ms in (1, 900000)],
        text_navigation=True, shutdown="guest-shutdown", physical="not_run"))
    hashes = {}
    for key in ("first", "confirm", "result", "manual", "refresh"):
        with Image.open(BytesIO(files[f"evidence/query-{key}.png"])) as frame:
            hashes[key] = fixture.sha(c.visual.memory_crop(frame).tobytes())
    files["evidence/question.json"] = fixture.encode(dict(
        source="/proc/meminfo", units="KiB", clock="guest uptime ms", previous=second,
        result=result, manual=result, refresh=fresh, receipts=receipts, dispatches=2, grants=1,
        charges=2, confirmed_reads=1, refresh_reads=1, memory_pixels_sha256=hashes))
    return files


@unittest.skipUnless(Image, "Pillow required")
class Candidate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.root = Path(folder.name).resolve()
        disk = c.r.disk
        with (cls.root / fixture.IMAGE).open("w+b") as stream:
            stream.truncate(disk.SECTORS * disk.SECTOR)
            for sector, block in disk.metadata():
                stream.seek(sector * disk.SECTOR)
                stream.write(block)
            stream.seek(0)
            cls.sha = hashlib.file_digest(stream, "sha256").hexdigest()
        cls.data = records(cls.sha)

    def setUp(self):
        fixture.write(self.root, self.sha, self.data)

    def cli(self, code, *args):
        proc = subprocess.run([sys.executable, "-B", c.__file__, *args], capture_output=True, timeout=30)
        self.assertEqual(proc.returncode, code, proc.stderr)
        self.assertFalse(proc.stderr)
        packet = json.loads(proc.stdout)
        for key, value in c.BLOCKED.items():
            self.assertEqual(packet[key], value)
        self.assertEqual(packet["packet"], "rejected" if code else "emulation_records_matched")
        self.assertEqual(packet.get("state_lab"), None if code else "matched")
        self.assertEqual(packet.get("system"), None if code else "matched")

    def test_complete_and_required_independent_pins(self):
        pins = ("--commit", fixture.COMMIT, "--image-sha256", self.sha)
        before = {p: p.stat().st_mtime_ns for p in self.root.rglob("*")}
        self.cli(0, self.root, *pins)
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in self.root.rglob("*")})
        for args in ((), (self.root,), (self.root, *pins[:2]), (".", *pins), (self.root, *pins, *pins),
                     (self.root, *pins[:-1], "e" * 64), (self.root, "--commit", "d" * 40, *pins[2:])):
            self.cli(1, *args)

    def rejected(self, evidence=None):
        with self.assertRaises((ValueError, RuntimeError, OSError)):
            if evidence is None or evidence == "missing-serial.log":
                c.inventory(self.root, c.r.Archive(self.root))
            else:
                check = {"crash": c.check_crash, "system": c.check_system}.get(
                    evidence.partition("-")[0], c.check_session)
                check(c.r.Archive(self.root), json.loads(self.data["evidence/boot.json"]))

    def replace(self, name, value):
        path = self.root / name
        path.write_bytes(value)
        sums = self.root / "SHA256SUMS"
        table = c.r.checksums(sums.read_bytes())
        table["./" + name] = fixture.sha(value)
        sums.write_bytes(fixture.manifest(table))

    def test_rehashed_boot_record_needs_all_three_runs(self):
        lines = self.data["boot.log"].splitlines(keepends=True)
        for index in (2, 3):
            with self.subTest(index=index):
                self.replace("boot.log", b"".join(lines[:index] + lines[index + 1:]))
                self.cli(1, self.root, "--commit", fixture.COMMIT, "--image-sha256", self.sha)

    def test_rehashed_inconsistencies(self):
        for name, field, value in (
            ("visual", "physical", "passed"), ("visual", "console_pid", 10), ("visual", "tasks", 20),
            ("question", "charges", 1), ("question", "grants", True),
            ("question", "memory_pixels_sha256", {}), ("question", "manual", None),
            ("crash", "probe_image_sha256", self.sha), ("crash", "automatic_text", 1),
            ("crash", "firmware_sha256", "f" * 64)):
            with self.subTest(name=name, field=field):
                path = f"evidence/{name}.json"
                self.replace(path, fixture.encode({**json.loads(self.data[path]), field: value}))
                self.rejected(name)
                self.replace(path, self.data[path])

    def test_production_labels(self):
        c.check_production(("distribution/pc/disk.py", "distribution/pc/font.py",
                            "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc", "drivers/extra.ko.xz",
                            "./drivers/python3.ko", "./lib/x86_64-linux-gnu/libgcc_s.so.1", "./bin/new"))
        for label in ("distribution/pc/crash_fixture.c", "distribution/pc/state_pack.py",
                      "distribution/pc/state_lab.py", "distribution/pc/lab-init", "./lab-load",
                      "./lab_guest.py", "./receipts.py", "./__pycache__/receipts.cpython-313.pyc",
                      "./lab-drivers/fat.ko", "./lab-data/R.DB", "./state.fat", "./lab-initrd.gz",
                      "./usr/bin/python3", "./bin/python", "./usr/local/bin/python3.13",
                      "./usr/lib/python3.13/io.py", "./lib/libpython3.13.so.1.0"):
            with self.subTest(label=label), self.assertRaises(ValueError):
                c.check_production([label])

    def test_rehashed_production_contamination(self):
        # Rebuild all outer checksums, including both stage manifests.
        for field, label in (("inputs.sha256", "distribution/pc/lab_guest.py"),
                             ("components.sha256", "./usr/bin/python3")):
            with self.subTest(field=field):
                files = self.data.copy()
                for stage in ("first/", "second/"):
                    files[stage + field] += fixture.manifest({label: fixture.sha(b"lab")})
                    sums = c.r.checksums(files[stage + "image.sha256"])
                    sums[field] = fixture.sha(files[stage + field])
                    files[stage + "image.sha256"] = fixture.manifest(sums)
                fixture.write(self.root, self.sha, files)
                archive = c.r.Archive(self.root)
                c.r.check_build(archive, fixture.IMAGE, self.sha, fixture.COMMIT)
                with self.assertRaises(ValueError):
                    c.check_inputs(archive)

    def test_rehashed_frames_and_events(self):
        serial = self.data["evidence/main-serial.log"]
        crash = self.data["evidence/crash-serial.log"]
        for path, value in (
            ("query-result.png", png(6, 5)), ("visual-home-zh.png", png(1)),
            ("visual-device.png", png(2, 5)), ("visual-text.png", png(9)),
            ("crash-device.png", png(1)), ("crash-home.png", fixture.PNG),
            ("system-en.png", png(1)), ("system-zh.png", png(14, system=True)),
            ("system-zh.png", png(15, 2, system=True)), ("system-text.png", png(2)),
            ("system-text.png", png(16, gui=False)),
            ("crash-serial.log", crash.replace(b"PC TEST REAP SIGBUS\n", b"")),
            ("main-serial.log", serial.replace(b"PC CANCEL\n", b"PC CANCEL\nPC DENIED\n")),
            ("main-serial.log", serial.replace(b"count=5", b"count=6")),
            ("missing-serial.log", b"PC READY\n")):
            with self.subTest(path=path):
                name = "evidence/" + path
                self.replace(name, value)
                if path.startswith("system-"):
                    # Exercise pixel checks even if both sets of hashes are rewritten.
                    # 两层摘要均被重算时仍须执行像素检查。
                    record = json.loads(self.data["evidence/system.json"])
                    record["screens_sha256"][path] = fixture.sha(value)
                    self.replace("evidence/system.json", fixture.encode(record))
                self.rejected(path)
                self.replace(name, self.data[name])
                if path.startswith("system-"):
                    self.replace("evidence/system.json", self.data["evidence/system.json"])

    def test_rehashed_swapped_languages_and_substituted_console(self):
        en, zh, text = ("evidence/system-" + page + ".png" for page in ("en", "zh", "text"))
        for changes in ({en: self.data[zh], zh: self.data[en]}, {text: png(17, gui=False, system=True)}):
            with self.subTest(pages=list(changes)):
                for path, value in changes.items():
                    self.assertNotEqual(value, self.data[path])
                    self.replace(path, value)
                archive = c.r.Archive(self.root)
                c.inventory(self.root, archive)
                for path, value in changes.items():
                    self.assertEqual(archive.read(path), value)
                self.rejected("system")
                for path in changes:
                    self.replace(path, self.data[path])

    def test_rehashed_system_report(self):
        path = "evidence/system.json"
        valid = json.loads(self.data[path])
        first, second = valid["samples"]
        hashes = valid["screens_sha256"]
        for changes in (
            dict(image_sha256="f" * 64), dict(initial_vars_sha256="f" * 64), dict(firmware_sha256="f" * 64),
            dict(usb_bytes_read=0), dict(usb_bytes_read=True), dict(usb_bytes_read=1.0),
            dict(keys="4ltq"), dict(resolution=[1280, 800]), dict(languages=["zh", "en"]),
            dict(screens_sha256={}), dict(screens_sha256={**hashes, "other.png": "a" * 64}),
            dict(screens_sha256={**hashes, "system-en.png": hashes["system-en.png"].upper()}),
            dict(screens_sha256={"evidence/" + key: value for key, value in hashes.items()}),
            dict(samples=[first]), dict(samples=[first, second, second]), dict(samples=[second, first]),
            dict(samples=[first, first]), dict(samples=[dict(first, ms=True), second]),
            dict(samples=[dict(first, ms=0), second]), dict(samples=[first, dict(second, ms=900001)]),
            dict(samples=[dict(first, interfaces=False), second]), dict(samples=[first, dict(second, interfaces=1)]),
            dict(samples=[dict(first, mounts=1), second]), dict(samples=[first, dict(second, swaps=1)]),
            dict(samples=[dict(first, state_kib=0), second]), dict(samples=[first, dict(second, extra=0)]),
            dict(text_navigation=1), dict(shutdown="host"), dict(physical="passed"), dict(unknown=True)):
            with self.subTest(changes=changes):
                self.replace(path, fixture.encode({**valid, **changes}))
                self.rejected("system")
        self.cli(1, self.root, "--commit", fixture.COMMIT, "--image-sha256", self.sha)

    def test_require_system_header_in_both_builds(self):
        files = self.data.copy()
        for stage in ("first/", "second/"):
            inputs = c.r.checksums(files[stage + "inputs.sha256"])
            del inputs["distribution/pc/system_status.h"]
            files[stage + "inputs.sha256"] = fixture.manifest(inputs)
            sums = c.r.checksums(files[stage + "image.sha256"])
            sums["inputs.sha256"] = fixture.sha(files[stage + "inputs.sha256"])
            files[stage + "image.sha256"] = fixture.manifest(sums)
        fixture.write(self.root, self.sha, files)
        archive = c.r.Archive(self.root)
        c.r.check_build(archive, fixture.IMAGE, self.sha, fixture.COMMIT)
        with self.assertRaises(ValueError):
            c.check_inputs(archive)

    def test_state_lab_rejects_rehashed_claims(self):
        path = "evidence/state-lab.json"
        valid = json.loads(self.data[path])
        first, second = valid["boots"]
        for changes in (
            dict(boots=[first]), dict(boots=[second, first]), dict(boots=[first, second, second]),
            dict(boots=[first, "PAOS STATE REPLAY 1 1 1"]),
            dict(boots=[first, "PAOS STATE REPLAY 2 1 1 REVOKED"]),
            dict(boots=[first, "PAOS STATE REPLAY 1 2 1 REVOKED"]),
            dict(boots=[first, "PAOS STATE REPLAY 1 1 2 REVOKED"]),
            dict(exit_codes=[0, False]), dict(exit_codes=[1, 0]), dict(exit_codes=[0, 1]),
            dict(kernel_sha256="a" * 64), dict(initrd_sha256="bad"),
            dict(initrd_sha256=fixture.sha(b"rescue")), dict(initrd_sha256=self.sha),
            dict(scope="live"), dict(physical="passed"), dict(disk_bytes=True),
            dict(filesystem="ext4"), dict(boot="usb"), dict(unknown=True)):
            with self.subTest(changes=changes):
                self.replace(path, fixture.encode({**valid, **changes}))
                with self.assertRaises(ValueError):
                    c.check_state_lab(c.r.Archive(self.root))
        self.cli(1, self.root, "--commit", fixture.COMMIT, "--image-sha256", self.sha)

    def test_missing_corrupt_and_uncontrolled_paths(self):
        for name in ("visual.json", "question.json", "crash.json", "state-lab.json", "visual-refresh.png",
                     "query-manual.png", "crash-text-home.png", "system.json",
                     "system-en.png", "system-zh.png", "system-text.png"):
            path = self.root / "evidence" / name
            path.unlink()
            self.rejected()
            path.write_bytes(self.data["evidence/" + name])
        (self.root / "boot.log").write_bytes(b"broken")
        self.rejected()
        (self.root / "boot.log").write_bytes(self.data["boot.log"])
        unexpected = self.root / "evidence/not-a-log"
        unexpected.touch()
        self.rejected()
        unexpected.unlink()
        with (self.root / "SHA256SUMS").open("ab") as stream:
            stream.write(b"0" * 64 + b"  ./../untrusted\n")
        self.rejected()
        for path in (self.root / ".." / self.root.name, Path("//network/path")):
            with patch.object(c.r, "Archive", side_effect=AssertionError), self.assertRaises(ValueError):
                c.review(path, fixture.COMMIT, self.sha)

    def test_links_and_fifo(self):
        path = self.root / "evidence/query-cancel.png"
        original = self.root / "evidence/home.png"
        path.unlink()
        try:
            os.link(original, path)
            self.rejected()
            path.unlink()
            if hasattr(os, "mkfifo"):
                os.mkfifo(path)
                self.rejected()
                path.unlink()
            if os.name == "nt":
                # An actual reparse point, without requesting symlink privileges.
                import _winapi
                with tempfile.TemporaryDirectory() as folder:
                    link = Path(folder) / "link"
                    _winapi.CreateJunction(str(self.root), str(link))
                    try:
                        with self.assertRaises(ValueError):
                            c.r.Archive(link)
                    finally:
                        link.rmdir()
            else:
                path.symlink_to(original)
                self.rejected()
        finally:
            path.unlink(missing_ok=True)
