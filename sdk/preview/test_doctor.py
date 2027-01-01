"""Clean extraction checks. / 全新解包检查。"""
import contextlib
import hashlib
from io import StringIO
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import doctor
finally:
    sys.path.pop(0)


class Doctor(unittest.TestCase):
    def setUp(self):
        self.bundle = Path(self.enterContext(tempfile.TemporaryDirectory())) / "private lab"
        for name in doctor._REQUIRED:
            path = self.bundle / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"sample")
        self.manifest = self.bundle / "SHA256SUMS"
        self.digest = hashlib.sha256(b"sample").hexdigest()
        self.text = "".join(f"{self.digest}  {name}\n" for name in sorted(doctor._REQUIRED))
        self.manifest.write_text(self.text, encoding="ascii")
        self.enterContext(contextlib.redirect_stdout(StringIO()))

    def test_bundle(self):
        self.assertEqual(doctor.verify(self.bundle), len(doctor._REQUIRED))
        (self.bundle / "examples/monitor.paos").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Checksum"):
            doctor.verify(self.bundle)

    def test_unlisted_import(self):
        (self.bundle / "sdk/extra.py").write_bytes(b"pass")
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            doctor.verify(self.bundle)

    def test_paths(self):
        for bad in ("../outside", "sdk/./live.py", "sdk/paos.py", "/etc/test", "C:/tmp/x"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.manifest.write_text(self.text + self.digest + "  " + bad, encoding="ascii")
                doctor.verify(self.bundle)

    def test_incomplete(self):
        self.manifest.write_text(self.text.splitlines()[0], encoding="ascii")
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            doctor.verify(self.bundle)

    @unittest.skipUnless(sys.platform == "linux", "Linux host probes")
    def test_missing_tools(self):
        with patch.object(doctor.os, "geteuid", return_value=1000), patch.dict(doctor.os.environ, PATH=""):
            self.assertEqual(doctor.main([str(self.bundle)]), 1)

    @unittest.skipUnless(sys.platform == "linux", "Linux host probes")
    def test_optional_tools(self):
        with patch.object(doctor.os, "geteuid", return_value=1000), patch.object(
                doctor, "probe", return_value="QEMU emulator version 10\n") as command:
            self.assertEqual(doctor.main([str(self.bundle)]), 0)
            self.assertEqual(command.call_count, 1)
            self.assertEqual(doctor.main([str(self.bundle), "--gui"]), 1)
            self.assertEqual(doctor.main([str(self.bundle), "--build"]), 1)

    @unittest.skipUnless(sys.platform == "linux", "Linux symlink checks")
    def test_parent_link(self):
        (self.bundle / "sdk").rename(self.bundle / "hidden")
        (self.bundle / "sdk").symlink_to("hidden")
        with self.assertRaisesRegex(ValueError, "Linked"):
            doctor.verify(self.bundle)


if __name__ == "__main__":
    unittest.main()
