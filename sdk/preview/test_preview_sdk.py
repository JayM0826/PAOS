"""Offline SDK checks, no QEMU needed. / SDK 离线验证，无需 QEMU。"""
from contextlib import ExitStack
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, main, mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import paos
    import live
finally:
    sys.path.pop(0)


class Toolkit(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.src = self.root / "example"
        self.manifest = paos.new(self.src, "org.example.snapshot")
        self.module = self.root / "app.wasm"
        self.module.write_bytes(paos.WASM)
        self.pkg = self.root / "example.paos"

    def build(self, quota=paos.DEFAULT_QUOTA):
        return paos.package(self.src, self.module, self.pkg, quota)

    def test_scoped_snapshot_packages(self):
        for cap in ("documents.read", "resources.read", "files.read", "process.read",
                    "network.read", "devices.read", "events.read"):
            with self.subTest(cap=cap):
                (self.src / "manifest.json").write_text(
                    json.dumps(dict(self.manifest, cap=cap)), encoding="utf-8")
                self.build()
                self.assertEqual(paos.inspect(self.pkg)["cap"], cap)
                self.pkg.unlink()
        for cap in ("files.write", "network.connect", ["events.read"], "devices.read "):
            with self.assertRaises(ValueError):
                paos.validate(dict(self.manifest, cap=cap))

    def test_stream_package_and_reopen(self):
        asset = self.src / "asset.bin"
        asset.write_bytes(bytes(range(256)) * 40960)
        record = self.build()
        self.assertEqual(record["asset"], 10 << 20)
        self.assertEqual(record["sha256"], sha256(self.pkg.read_bytes()).hexdigest())
        self.assertEqual(record, paos.inspect(self.pkg))
        with self.assertRaises(FileExistsError):
            self.build()
        self.assertEqual(record, paos.inspect(self.pkg))

    def test_reject_duplicate_fields_wrong_types_and_lengths(self):
        valid = paos.header(dict(self.manifest, asset=0, wasm=8))
        for line in (valid.replace(b'"version":1', b'"version":true'),
                     valid.replace(b'"version":1', b'"version":9223372036854775808'),
                     valid.replace(b'"asset":0', b'"asset":0,"asset":0'),
                     valid.replace(b'"asset":0', b'"asset":1'),
                     valid.replace(b'"wasm":8', b'"wasm":7'),
                     valid.replace(b'"resources.read"', b'"system.write"'),
                     valid.replace(b'org.', b'org1.'), valid + b"\n"):
            self.pkg.write_bytes(paos.MAGIC + line + paos.WASM)
            with self.assertRaises(ValueError):
                paos.inspect(self.pkg)

    def test_reject_over_quota_and_preexisting_project(self):
        with self.assertRaises(FileExistsError):
            paos.new(self.src, "org.example.other")
        with self.assertRaises(ValueError):
            self.build(32)
        self.assertFalse(self.pkg.exists())

    def test_binary_command_and_reject_wrong_pin(self):
        pin = self.build()["sha256"]
        with ExitStack() as stack:
            with self.assertRaises(ValueError):
                live._prepare(("install", str(self.pkg), "0" * 64), stack)
            line, fp, size = live._prepare(("update", str(self.pkg), pin), stack)
            self.assertEqual(json.loads(line), ["update", pin, str(self.pkg.stat().st_size)])
            self.assertEqual(fp.read(size), self.pkg.read_bytes())
            text = self.root / "中文 sample.txt"
            text.write_bytes("例".encode())
            line, fp, size = live._prepare(("put", "a", "b", str(text)), stack)
            self.assertEqual(json.loads(line), ["put", "a", "b", "3"])
            self.assertEqual(fp.read(size), text.read_bytes())
            line, _, _ = live._prepare(("logs", "id"), stack)
            self.assertEqual(json.loads(line), ["history", "id"])
            text.write_bytes(b"a" * 524289)
            with self.assertRaises(ValueError):
                live._prepare(("put", "a", "b", str(text)), stack)
            with self.assertRaises(ValueError):
                live._prepare(("grant", "a" * 4097), stack)

    def test_windows_paths_keep_backslashes(self):
        self.assertEqual(live.split(r'put work a "D:\my docs\a.txt"'),
                         ["put", "work", "a", r"D:\my docs\a.txt"])

    def test_checksum_and_exclusive_lock(self):
        lines = []
        for name in live._BUNDLE:
            path = self.root / name
            path.write_bytes(name.encode())
            lines.append(live._sha(path) + "  " + name + "\n")
        sums = self.root / "SHA256SUMS"
        sums.write_text("".join(lines), encoding="utf-8")
        with mock.patch.object(live, "_DISK_SIZE", len("blank.img")):
            live.verify(self.root)
            with ExitStack() as stack:
                session = self.root / "session"
                live._private(session, stack)
                with self.assertRaises(OSError):
                    live._private(session, stack)
                qemu = live._machine(self.root, session, self.root)
                for name in ("-nic", "-monitor", "-display"):
                    self.assertEqual(qemu[qemu.index(name) + 1], "none")
                state = session / "state.img"
                state.write_bytes(b"incomplete")
                with self.assertRaises(ValueError):
                    live._machine(self.root, session, self.root)
                self.assertEqual(state.read_bytes(), b"incomplete")
            (self.root / "boot.img").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                live.verify(self.root)

    def test_protocol_never_retries_uncertain_reply(self):
        for answer in (b"", b'{"ok":true}\n', b"partial"):
            with self.subTest(answer=answer):
                vm = live.Console(self.root, self.root)
                vm._ready = True
                vm._proc = mock.Mock(stdin=BytesIO(), stdout=BytesIO(answer))
                with self.assertRaises(ValueError):
                    vm.call("list")
                with self.assertRaises(ValueError):
                    vm.call("list")
                self.assertEqual(vm._proc.stdin.getvalue(), b'["list"]\n')

    def test_standalone_build_entry(self):
        result = subprocess.run([sys.executable, "-I", "-B", str(paos.SDK / "paos.py"),
                                 "new", str(self.root / "new project")],
                                check=True, stdout=subprocess.PIPE)
        self.assertEqual(json.loads(result.stdout), self.manifest)


if __name__ == "__main__":
    main()
