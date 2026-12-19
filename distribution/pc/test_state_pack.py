"""State lab packaging only. / 只验证隔离状态实验的临时内存文件系统。"""
import gzip
import io
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import state_pack as pack


KERNEL = "6.12.0+fixture-amd64"
PREFIX = f"/lib/modules/{KERNEL}/kernel/"
FILE = stat.S_IFREG | 0o644
DIR = stat.S_IFDIR | 0o755
BASE = {"dev": (DIR, b""), "proc": (DIR, b""), "sys": (DIR, b""),
        "busybox": (FILE | 0o100, b"base"),
        "drivers": (DIR, b""), "drivers/usb-storage.ko": (FILE, b"USB"),
        "load": (FILE, b"/drivers/usb-storage.ko\n"),
        "lib": (DIR, b""), "lib/libc.so.6": (FILE | 0o111, b"same")}


def newc(entries):
    out = io.BytesIO()
    pack.write_newc(out, entries)
    return out.getvalue()


def fake_runtime(put):
    put("usr/bin/python3", b"fixture", 0o755)
    put("lib/libc.so.6", b"same", 0o755)


def tool(program, *args):
    if program == "modprobe":
        assert args[:4] == ("--show-depends", "-S", KERNEL, "--ignore-install")
        module = args[-1]
        if module == "vfat":
            return (f"insmod {PREFIX}storage/usb_storage.ko.gz\n"
                    f"insmod {PREFIX}fs/fat/fat.ko.xz\n"
                    f"insmod {PREFIX}fs/fat/vfat.ko.zst\n").encode()
        if module == "nls_cp437":
            return (f"insmod /usr{PREFIX}fs/fat/fat.ko.xz\n"
                    f"insmod {PREFIX}nls/nls_cp437.ko.gz\n").encode()
        assert module == "nls_ascii"
        return b"builtin nls_ascii\n"
    assert program in ("xz", "zstd", "gzip") and args[0] == "-dc"
    return b"\x7fELF" + program.encode()


class Overlay(unittest.TestCase):
    def test_append_preserves_primary_and_orders_drivers(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(pack, "runtime", fake_runtime), \
                patch.object(pack, "run", side_effect=tool):
            source = Path(tmp) / "original.gz"
            seed = gzip.compress(newc(BASE), mtime=0)
            source.write_bytes(seed)
            dest = pack.extend(source, Path(tmp) / "lab.gz", KERNEL)
            self.assertEqual(source.read_bytes(), seed)
            self.assertEqual(dest.stat().st_nlink, 1)
            self.assertTrue(dest.read_bytes().startswith(seed))
            extra = pack.original(dest.read_bytes()[len(seed):])
            self.assertFalse(BASE.keys() & extra.keys())
            self.assertEqual(extra["lab-load"][1].decode().splitlines(), [
                "/lab-drivers/fat.ko", "/lab-drivers/vfat.ko", "/lab-drivers/nls_cp437.ko"])
            self.assertEqual(extra["lab-drivers/vfat.ko"][1], b"\x7fELFzstd")
            self.assertEqual(extra["lab-init"][0], stat.S_IFREG | 0o700)
            self.assertEqual(extra["lab-data"], (stat.S_IFDIR | 0o700, b""))
            self.assertEqual(extra["usr/bin/python3"][0], stat.S_IFREG | 0o755)
            for name in ("lab-init", "lab_guest.py", "receipts.py"):
                self.assertEqual(extra[name][1], (pack.HERE / name).read_bytes())
            with self.assertRaises(FileExistsError):
                pack.extend(source, dest, KERNEL)
            self.assertEqual(seed, source.read_bytes())

    def test_reject_malformed_archive_or_overwrite(self):
        raw = newc(BASE)
        self.assertEqual(len(raw) % 512, 0)
        for bad in (raw[:110], raw.replace(b"070701", b"070702", 1),
                    raw.replace(b"load\0", b"../a\0"), raw + b"extra"):
            with self.assertRaises(ValueError):
                pack.original(gzip.compress(bad))
        with patch.object(pack, "run", side_effect=tool), \
                patch.object(pack, "runtime", lambda put: put("lib/libc.so.6", b"different", 0o755)):
            with self.assertRaisesRegex(ValueError, "primary file"):
                pack.additions(BASE, KERNEL)
        for name in ("/init", "../host", "usr/../bin/init", "usr//bin", "lib\\a", "x\ny"):
            with self.assertRaises(ValueError):
                newc({name: (FILE, b"bad")})

    def test_no_driver_execution_or_ambiguous_library_names(self):
        plan = f"insmod {PREFIX}fs/fat/vfat.ko.xz"
        self.assertEqual(pack.driver_plan(KERNEL, "", [plan + " \t\n"]),
                         pack.driver_plan(KERNEL, "", [plan]))
        self.assertEqual(pack.driver_plan(KERNEL, "", ["builtin nls_ascii \n"]), [])
        for line in ("", "install false", f"insmod {PREFIX}../escape.ko",
                     "insmod /lib/modules/wrong/kernel/vfat.ko",
                     f"insmod {PREFIX}one.ko option=1",
                     f"insmod {PREFIX}a/dup.ko\ninsmod {PREFIX}b/dup.ko"):
            with self.assertRaises(ValueError):
                pack.driver_plan(KERNEL, "", [line])
        result = pack.libraries("ext.so:\n\tstatically linked\n/usr/bin/python3:\n linux-vdso.so.1 (0x00)\n"
                                " libffi.so.8\t=> /lib/x86_64-linux-gnu/libffi.so.8 (0x01)\n"
                                " /lib64/ld-linux-x86-64.so.2 (0x02)\n")
        self.assertEqual(result, ["lib/x86_64-linux-gnu/libffi.so.8", "lib64/ld-linux-x86-64.so.2"])
        for bad in ("libffi.so.8 => not found", "lib.so => /tmp/lib.so", "/lib/../escape"):
            with self.assertRaises(ValueError):
                pack.libraries(bad)

    def test_external_newc_reader(self):
        if sys.platform == "linux" and shutil.which("cpio"):
            reader = ["cpio", "--quiet", "-it"]
        elif sys.platform == "win32" and shutil.which("tar.exe"):
            reader = ["tar.exe", "-tf", "-"]  # Windows libarchive
        else:
            self.skipTest("GNU cpio or Windows libarchive required")
        proc = subprocess.run(reader, input=newc(BASE),
                              check=True, capture_output=True, timeout=10)
        self.assertEqual(proc.stdout.decode("ascii").splitlines(), sorted(BASE))

    @unittest.skipUnless(sys.platform == "linux" and shutil.which("ldd") and
                         Path("/usr/bin/python3").resolve() == Path(sys.executable).resolve(),
                         "Debian builder Python required")
    def test_relocated_stdlib_and_sqlite(self):
        # No chroot, privileges or disks. Assert imports use the copied Python
        # tree. Only the real two-boot run exercises the kernel and guest loader.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def put(name, payload, mode):
                target = root / pack.valid(name)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(payload)
                target.chmod(mode)

            pack.runtime(put)
            self.assertTrue(list(root.rglob("libsqlite3.so.*")))
            self.assertFalse(list(root.rglob("*.pyc")))
            script = """
import _sqlite3, ctypes, pathlib, sqlite3, sys, tempfile, typing
root = pathlib.Path(sys.prefix)
assert root == pathlib.Path.cwd() / 'usr'
for module in (_sqlite3, sqlite3, ctypes, tempfile, typing):
    assert pathlib.Path(module.__file__).is_relative_to(root)
db = sqlite3.connect(':memory:')
assert db.execute('SELECT 42').fetchone() == (42,)
db.close()
"""
            subprocess.run([root / "usr/bin/python3", "-B", "-S", "-c", script],
                           env={"PYTHONHOME": str(root / "usr")}, cwd=root, check=True, timeout=15)


if __name__ == "__main__":
    unittest.main()
