"""Offline viewer contract checks. / 离线回执查看器契约检查。"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from . import view


PIN = "a" * 64


def receipt():
    return dict(schema="paos.triad.v1", manifest_sha256=PIN,
                sha256={"full.img": "b" * 64, "Image": "c" * 64,
                        "edge.cpio.gz": "d" * 64, "micro.elf": "e" * 64},
                boots={"full": 3, "edge": 2, "micro": 2}, trace=view.TRACE.copy(),
                result="FULL DONE 1 12 ON", offline=True, elapsed_ms=23007)


def page(report, pin=PIN):
    return view.render(json.dumps(report).encode(), pin)


class Viewer(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "linux", "Linux serial fixture")
    def test_runner_trace(self):
        from .test_run import RunnerTests
        fixture = RunnerTests("test_offline")
        fixture.setUp()
        self.addCleanup(fixture.tearDown)
        fixture.exercise("ok")
        html = page(receipt() | fixture.report)
        for literal in ("23.007 s", "12 lx", "FULL DONE 1 12 ON", "full exited 0",
                        "default-src 'none'", "模拟灯", "Simulation only.", PIN,
                        *receipt()["sha256"].values()):
            self.assertIn(literal, html)
        for forbidden in ("<script", "<img", "url(", "http:", "https:", "href="):
            self.assertNotIn(forbidden, html.lower())

    def test_complete_order_and_exact_result(self):
        r = receipt()
        self.assertEqual(r["trace"].count("full exited 0"), 3)
        for i in range(len(r["trace"])):
            trace = r["trace"].copy()
            trace.pop(i)
            with self.subTest(index=i), self.assertRaises(ValueError):
                page(r | {"trace": trace})
        trace = r["trace"].copy()
        i = trace.index("full> FULL OFFLINE") + 1
        trace[i], trace[i + 1] = trace[i + 1], trace[i]
        for changed in (trace, r["trace"] + ["edge> DENY"], [None], [], None):
            with self.assertRaises(ValueError):
                page(r | {"trace": changed})

    def test_strict_schema_and_pin(self):
        r = receipt()
        for key in r:
            with self.assertRaises(ValueError):
                page({k: v for k, v in r.items() if k != key})
        for bad in ({"schema": "other"}, {"offline": 1}, {"offline": False},
                    {"result": "<script>"}, {"secret": 1}, {"elapsed_ms": True},
                    {"elapsed_ms": 0}, {"elapsed_ms": -1}, {"elapsed_ms": 1.2},
                    {"elapsed_ms": float("nan")}, {"elapsed_ms": 2**40},
                    {"boots": r["boots"] | {"full": 3.0}},
                    {"boots": r["boots"] | {"full": 2, "edge": 3}},
                    {"boots": r["boots"] | {"other": 0}}):
            with self.assertRaises(ValueError):
                page(r | bad)
        for pin in ("f" * 64, "abc", PIN.upper(), PIN + "\n"):
            with self.assertRaises(ValueError):
                page(r, pin)
        for bad in ("<img>", "0" * 63, "Z" * 64, "c" * 64, PIN, [], None):
            with self.assertRaises(ValueError):
                page(r | {"sha256": r["sha256"] | {"full.img": bad}})
        for bad in (None, {}, r["sha256"] | {"other.img": "1" * 64}):
            with self.assertRaises(ValueError):
                page(r | {"sha256": bad})

    def test_duplicate_keys_size_and_utf8(self):
        raw = json.dumps(receipt()).encode()
        duplicate = raw.replace(b'"edge": 2', b'"edge": 99, "edge": 2')
        for malformed in (duplicate, b"[]", b"{", b"\xff", raw * 2, raw + b" " * view.LIMIT):
            with self.assertRaises(ValueError):
                view.render(malformed, PIN)

    def test_cli_only_emits_html_after_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp).resolve() / "report.json"
            body = json.dumps(receipt()).encode()
            path.write_bytes(body)
            cmd = [sys.executable, "-B", "-m", "distribution.triad.view", path, "--sha256"]
            result = subprocess.run(cmd + [PIN], capture_output=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.decode(), page(receipt()))
            self.assertEqual(path.read_bytes(), body)
            for args in (cmd[:-1], cmd + ["e" * 64]):
                result = subprocess.run(args, capture_output=True, timeout=15)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(result.stdout)
            path.write_bytes(b"x" * (view.LIMIT + 1))
            with self.assertRaises(ValueError):
                view.read_report(path)
            if sys.platform == "linux":
                path.write_bytes(body)
                alias = path.with_name("alias")
                alias.symlink_to(path)
                with self.assertRaises(ValueError):
                    view.read_report(alias)


if __name__ == "__main__":
    unittest.main()
