"""Host-only component and artifact checks. / 仅在宿主检查组件和产物。"""

import gzip
import json
import os
from pathlib import Path
import shutil
import stat
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import build


def newc(*names):
    raw = bytearray()
    for name in (*names, "TRAILER!!!"):
        mode = 0 if name == "TRAILER!!!" else stat.S_IFREG | 0o644
        fields = [0, mode, 0, 0, 1, 0, 0, 0, 0, 0, 0, len(name) + 1, 0]
        raw.extend(("070701" + "".join(f"{i:08X}" for i in fields) + name + "\0").encode("ascii"))
        raw.extend(bytes(-len(raw) % 4))
    return gzip.compress(raw + bytes(-len(raw) % 512))


class BuildTests(unittest.TestCase):
    def test_profiles(self):
        self.assertEqual(set(build.select("all", "x86_64")), {"full", "edge"})
        self.assertEqual(set(build.select("all", "cortex-m3")), {"micro"})
        self.assertEqual(set(build.select("all", "all")), set(build.TARGETS))
        for pair in (("full", "cortex-m3"), ("micro", "x86_64"), ("edge", "aarch64"), ("tiny", "all")):
            with self.assertRaises(ValueError):
                build.select(*pair)
        edge = build.components("edge")
        self.assertLessEqual({"core", "services", "persistent", "pair"}, edge.keys())
        self.assertFalse({"planner", "console", "full"} & edge.keys())
        self.assertIn("distribution/unified/link_state.py", edge["pair"]["files"])
        history = "distribution/unified/history.py"
        self.assertIn(history, build.components("full")["full"]["files"])
        self.assertFalse(any(history in spec["files"] for spec in edge.values()))
        self.assertLessEqual({"planner", "console", "services"}, build.components("full").keys())
        self.assertEqual(set(build.components("micro")), {"mps2-an385", "micro"})

    def test_graph(self):
        for deps, paths in [(("unknown",), ()), (("core",), ()), ((), ("bin/paos",))]:
            with patch.dict(build.REGISTRY, linux=(deps, paths)), self.assertRaises(ValueError):
                build.components("full")

    def test_archive(self):
        one = newc("a")
        self.assertEqual(build.archive(one), {"a": build.sha(b"")})
        for bad in (one + one, one[:-1], newc("a", "a"), newc("../x"), newc("/a"), newc("a//a")):
            with self.assertRaises(ValueError):
                build.archive(bad)

    def test_no_reuse(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            with self.assertRaises(ValueError):
                build.absolute(root / ".." / "bad")
            with self.assertRaises(ValueError):
                build.absolute("relative")
            with self.assertRaises((FileExistsError, ValueError)):
                build.build(root, "micro", "all")
            with self.assertRaises(ValueError):
                build.build(root / "missing", "full", "all")
            self.assertEqual(list(root.iterdir()), [])

    @unittest.skipUnless(sys.platform == "linux" and os.geteuid() and
                         shutil.which("clang") and shutil.which("ld.lld"), "nonroot Linux + LLVM")
    def test_real_micro(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp).resolve() / "bundle"
            pin = build.build(out, "micro", "all")
            self.assertEqual(build.verify(out, pin, "micro", "cortex-m3"), pin)
            manifest = out / build.MANIFEST
            self.assertNotIn(str(out), manifest.read_text())
            self.assertEqual(set(json.loads(manifest.read_bytes())["artifacts"]), {"micro/indicator.elf"})
            with self.assertRaises(ValueError):
                build.verify(out, pin)
            with self.assertRaises(ValueError):
                build.verify(out, "0" * 64, "micro")
            extra = out / "micro" / "extra"
            extra.touch()
            with self.assertRaises(ValueError):
                build.verify(out, pin, "micro")
            extra.unlink()
            elf = out / "micro" / build.ELF
            elf.write_bytes(elf.read_bytes().replace(b"READY MICRO 3", b"READY MICRO 2"))
            with self.assertRaisesRegex(ValueError, "capability"):
                build.verify(out, pin, "micro")
