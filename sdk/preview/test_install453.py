"""Offline developer kit installation. / 离线开发套件安装。"""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import install453
finally:
    sys.path.pop(0)


class Installer(TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root = self.base / "bundle"
        self.dest = self.base / "my SDK"
        self.pins = self.root / "SHA256SUMS"
        lines = []
        for name in install453.FILES:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            data = name.encode()
            if name in ("sdk/paos.py", "sdk/paos.rs"):
                data = Path(__file__).with_name(path.name).read_bytes()
            path.write_bytes(data)
            lines.append(f"{sha256(data).hexdigest()}  {name}\n")
        self.pins.write_text("".join(lines), encoding="ascii")

    def test_new_project_without_original_bundle(self):
        (self.root / "boot.img").write_bytes(b"not for installation")
        install453.install(self.root, self.dest)
        self.root.rename(self.base / "unavailable")
        self.assertFalse((self.dest / "boot.img").exists())
        for line in (self.dest / "SHA256SUMS").read_text().splitlines():
            digest, name = line.split("  ")
            self.assertEqual(sha256((self.dest / name).read_bytes()).hexdigest(), digest)
        subprocess.run([sys.executable, "-IB", "sdk/paos.py", "new", "snapshot"],
                       cwd=self.dest, check=True, capture_output=True)
        self.assertTrue((self.dest / "snapshot/main.rs").is_file())

    def test_existing_directory_and_bundle_child(self):
        self.dest.mkdir()
        with self.assertRaises(FileExistsError):
            install453.install(self.root, self.dest)
        self.assertEqual(list(self.dest.iterdir()), [])
        with self.assertRaises(ValueError):
            install453.install(self.root, self.root / "extra")

    def test_bad_or_ambiguous_manifest(self):
        original = self.pins.read_bytes()
        for data in (original * 2, original.split(b"\n", 1)[1],
                     original + b"0" * 64 + b"  ../escape\n"):
            self.pins.write_bytes(data)
            with self.assertRaises(ValueError):
                install453.install(self.root, self.dest)
            self.assertFalse(self.dest.exists())

    def test_corruption_and_hard_link(self):
        item = self.root / install453.FILES[-1]
        original = item.read_bytes()
        item.write_bytes(b"unexpected")
        with self.assertRaises(ValueError):
            install453.install(self.root, self.dest)
        item.write_bytes(original)
        (self.base / "alias").hardlink_to(item)
        with self.assertRaises(ValueError):
            install453.install(self.root, self.dest)
        self.assertFalse(self.dest.exists())

    def test_directory_link_source_and_destination(self):
        alias = self.base / "alias"
        try:
            alias.symlink_to(self.base, target_is_directory=True)
        except OSError:
            self.skipTest("directory symlinks unavailable")
        with self.assertRaises(ValueError):
            install453.install(self.root, alias / self.dest.name)
        with self.assertRaises(ValueError):
            install453.install(alias / "bundle", self.dest)

    def test_write_failure_leaves_no_partial_kit(self):
        original = Path.open

        def attempt(path, mode="r", *args, **kwargs):
            if mode == "xb" and path.name == "main.rs":
                raise OSError("test storage failure")
            return original(path, mode, *args, **kwargs)

        with mock.patch.object(Path, "open", attempt), self.assertRaises(OSError):
            install453.install(self.root, self.dest)
        self.assertFalse(self.dest.exists())
