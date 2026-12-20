"""Dispatcher and output checks using synthetic fixtures. / 使用合成样本检验调度与产物核验。"""
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from distribution.pc.state_pack import write_newc
from distribution.triad import build as triad


def fake_component(name, out, env):
    if name == "micro":
        elf = bytearray(52)
        elf[:7] = b"\x7fELF\x01\x01\x01"
        elf[16:24] = b"\x02\x00\x28\x00\x01\x00\x00\x00"
        (out / "micro.elf").write_bytes(elf)
    elif name == "edge":
        elf = bytearray(64)
        elf[:7] = b"\x7fELF\x02\x01\x01"
        elf[18:20] = b"\xb7\0"
        buf = io.BytesIO()
        write_newc(buf, {"dev": (stat.S_IFDIR | 0o755, b""), "init": (stat.S_IFREG | 0o755, elf)})
        (out / "edge.cpio.gz").write_bytes(gzip.compress(buf.getvalue()))
    elif name == "kernel":
        assert env["PAOS_KERNEL_ARCH"] == "arm64"
        (out / "Image").write_bytes(bytes(56) + b"ARM\x64")
        src = triad.ROOT / "distribution/triad/kernel"
        banner = b"# Linux/arm64 6.12.122 Kernel Configuration\nCONFIG_ARM64=y\n"
        (out / "arm64.config").write_bytes(
            banner + (src / "common.config").read_bytes() + (src / "arm64.config").read_bytes())
    else:
        raise AssertionError("unexpected component")


class BuildTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name).resolve() / "release"
        self.manifest = self.out / triad.MANIFEST
        self.firmware = self.out / "micro.elf"

    def fixture(self, profile="micro"):
        with patch.object(triad, "_run", side_effect=fake_component) as run:
            digest = triad.build(self.out, profile)
        self.assertEqual(hashlib.sha256(self.manifest.read_bytes()).hexdigest(), digest)
        self.assertEqual(triad.verify(self.out, expected_sha256=digest), digest)
        return [call.args[0] for call in run.call_args_list]

    def test_micro_only_no_linux_or_full_inputs(self):
        self.assertEqual(self.fixture(), ["micro"])
        document = json.loads(self.manifest.read_bytes())
        self.assertEqual(set(document["targets"]), {"micro"})
        self.assertEqual(set(document["artifacts"]), {"micro.elf"})
        self.assertFalse(any("kernel/" in name for name in document["recipes"]))
        for profile in ("full", "edge", "all"):
            with self.assertRaises(ValueError):
                triad.verify(self.out, profile)

    def test_edge_and_config(self):
        self.assertEqual(self.fixture("edge"), ["kernel", "edge"])
        config = self.out / "arm64.config"
        config.write_bytes(config.read_bytes().replace(b"CONFIG_SERIAL_AMBA_PL011=y", b""))
        with self.assertRaisesRegex(ValueError, "config drift"):
            triad.verify(self.out)

    def test_cross_target_swap(self):
        self.fixture("edge")
        (self.out / "Image").write_bytes(b"not ARM")
        with self.assertRaisesRegex(ValueError, "ARM64"):
            triad.verify(self.out)

    def test_duplicate_key_or_target_claim(self):
        self.fixture()
        raw = self.manifest.read_bytes()
        for changed in (b'{"schema":"fake",' + raw[1:], raw.replace(b"cortex-m3", b"cortex-m4")):
            self.manifest.write_bytes(changed)
            with self.assertRaisesRegex(ValueError, "manifest mismatch"):
                triad.verify(self.out)

    def test_corruption_and_external_pin(self):
        self.fixture()
        original = hashlib.sha256(self.manifest.read_bytes()).hexdigest()
        self.firmware.write_bytes(self.firmware.read_bytes() + b"x")
        with self.assertRaisesRegex(ValueError, "manifest mismatch"):
            triad.verify(self.out)
        self.manifest.write_bytes(triad._record(self.out, "micro", checking=True))
        with self.assertRaisesRegex(ValueError, "unexpected manifest digest"):
            triad.verify(self.out, expected_sha256=original)

    def test_recipe_drift(self):
        self.fixture()
        with patch.object(triad, "recipes", return_value={}):
            with self.assertRaisesRegex(ValueError, "manifest mismatch"):
                triad.verify(self.out)

    def test_extra_files_and_hard_links(self):
        self.fixture()
        extra = self.out / "Image"
        extra.write_bytes(b"mixed")
        with self.assertRaises(ValueError):
            triad.verify(self.out)
        extra.unlink()
        os.link(self.firmware, self.out.parent / "copy")
        with self.assertRaisesRegex(ValueError, "invalid output"):
            triad.verify(self.out)

    def test_existing_directory_never_reused(self):
        self.out.mkdir()
        with patch.object(triad, "_run") as run, self.assertRaises(FileExistsError):
            triad.build(self.out)
        run.assert_not_called()

    def test_kernel_failure_prevents_publication(self):
        with patch.object(triad, "_run", side_effect=subprocess.CalledProcessError(1, "make")) as run:
            with self.assertRaises(subprocess.CalledProcessError):
                triad.build(self.out)
        self.assertEqual(run.call_count, 1)
        self.assertEqual(run.call_args.args[2]["PAOS_KERNEL_ARCH"], "all")
        self.assertFalse(self.manifest.exists())

    def test_all_components_and_failure_barrier(self):
        def incomplete(name, out, env):
            if name == "kernel":
                (out / "Image").write_bytes(b"fixture")
            else:
                self.assertTrue((out / "Image").is_file())
                if name == "edge":
                    raise subprocess.CalledProcessError(2, "edge")

        with patch.object(triad, "_run", side_effect=incomplete) as run:
            with self.assertRaises(subprocess.CalledProcessError):
                triad.build(self.out)
        self.assertCountEqual([call.args[0] for call in run.call_args_list], ["kernel", *triad.TARGETS])
        self.assertFalse(self.manifest.exists())


if __name__ == "__main__":
    unittest.main()
